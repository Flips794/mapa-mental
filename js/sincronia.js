/* =========================================================
   Sincronia com o GitHub — salva primeiro neste aparelho e
   envia ao repositório quando há internet.
   - Sem internet: abre com a cópia do aparelho e guarda as
     alterações; elas sobem sozinhas quando a conexão volta
     (mesmo que a aba tenha sido fechada).
   - Vários aparelhos com o mesmo token: se o arquivo mudou no
     repositório, junta as versões (Mescla) em vez de sobrescrever.
   ========================================================= */
(function(root){
"use strict";

function CriarSincronia(opts){
  const remoto = opts.remoto, local = opts.local;
  const resolver = opts.resolver;
  const igual = opts.igual || ((a, b) => JSON.stringify(a) === JSON.stringify(b));
  const idAba = opts.idAba || ('a' + Math.random().toString(36).slice(2, 10));
  const atraso = opts.atraso == null ? 6000 : opts.atraso;          // envia depois de uma pausa sem alterações…
  const maxEspera = opts.maxEspera == null ? 30000 : opts.maxEspera;  // …mas nunca espera mais do que isto
  const prefixo = 'ghc:' + (opts.escopo || '') + '|';
  const chavePend = prefixo + '__pendentes';
  const mem = new Map();                  // espelho rápido da cópia do aparelho
  const filas = new Map();                // uma alteração por chave por vez
  const est = { pendentes: 0, offline: false, enviando: false, erroChave: false, semCopiaLocal: false, ultimoEnvio: null };
  let timer = null, enviando = null, primeiroPendente = 0;

  const avisar = () => { if (opts.aoEstado) try { opts.aoEstado(Object.assign({}, est)); } catch (e) {} };
  const mudar = (o) => { let m = false; for (const k in o) if (est[k] !== o[k]){ est[k] = o[k]; m = true; } if (m) avisar(); };
  const ck = (k) => prefixo + k;

  async function lerCache(k){
    if (mem.has(k)) return mem.get(k);
    let v; try { v = await local.get(ck(k)); } catch (e) { v = undefined; }
    if (v !== undefined) mem.set(k, v);
    return v;
  }
  async function gravarCache(k, v){
    // sempre relê do aparelho: outra aba pode ter gravado
    mem.set(k, v);
    let ok = false; try { ok = await local.set(ck(k), v); } catch (e) { ok = false; }
    if (ok === false) mudar({ semCopiaLocal: true });
  }
  async function apagarCache(k){ mem.delete(k); try { await local.del(ck(k)); } catch (e) {} }
  async function lerPend(){ let l; try { l = await local.get(chavePend); } catch (e) {} return Array.isArray(l) ? l : (mem.get('__pend') || []); }
  async function gravarPend(l){ mem.set('__pend', l); try { await local.set(chavePend, l); } catch (e) {} mudar({ pendentes: l.length }); }
  async function addPend(k){ const l = await lerPend(); if (!l.includes(k)){ l.push(k); await gravarPend(l); } else mudar({ pendentes: l.length }); }
  async function rmPend(k){ const l = (await lerPend()).filter(x => x !== k); await gravarPend(l); }

  function fila(k, fn){
    const ant = filas.get(k) || Promise.resolve();
    const p = ant.then(fn, fn);
    filas.set(k, p.catch(() => {}));
    return p;
  }
  const relerAparelho = (k) => { mem.delete(k); return lerCache(k); };   // outra aba pode ter mexido

  /* ---------- leitura: GitHub quando dá; senão, a cópia do aparelho ---------- */
  async function ler(k){
    const e0 = await relerAparelho(k);
    if (e0 && e0.pendente){ agendar(); return e0.apagar ? undefined : e0.valor; }
    let r;
    try { r = await remoto.ler(k); }
    catch (err){
      if (err && err.auth){ mudar({ erroChave: true }); throw err; }
      mudar({ offline: true });
      if (e0) return e0.apagar ? undefined : e0.valor;
      throw Object.assign(err || new Error('sem internet'), { rede: true });
    }
    mudar({ offline: false, erroChave: false });
    return fila(k, async () => {
      const e = await relerAparelho(k);
      if (e && e.pendente) return e.apagar ? undefined : e.valor;         // alteração local chegou durante a leitura
      if (r === undefined){ if (e) await apagarCache(k); return undefined; }
      await gravarCache(k, { valor: r.valor, base: r.valor, sha: r.sha, pendente: false, ver: (e && e.ver) || 0, em: Date.now() });
      return r.valor;
    });
  }

  /* ---------- gravação: no aparelho na hora; envio logo depois ---------- */
  async function gravar(k, v){
    await fila(k, async () => {
      const e = await relerAparelho(k) || {};
      let valor = v;
      // outra aba deixou uma alteração ainda não enviada: junta com ela
      if (e.pendente && !e.apagar && e.autor && e.autor !== idAba && resolver) valor = resolver(k, e.base, v, e.valor).valor;
      await gravarCache(k, { valor, base: e.base, sha: e.sha, pendente: true, apagar: false, ver: (e.ver || 0) + 1, autor: idAba });
      await addPend(k);
    });
    agendar();
    return true;
  }
  async function apagar(k){
    await fila(k, async () => {
      const e = await relerAparelho(k) || {};
      await gravarCache(k, { valor: undefined, base: e.base, sha: e.sha, pendente: true, apagar: true, ver: (e.ver || 0) + 1, autor: idAba });
      await addPend(k);
    });
    agendar();
    return true;
  }

  /* ---------- envio ---------- */
  function agendar(){
    const agora = Date.now();
    if (!primeiroPendente) primeiroPendente = agora;
    if (timer){
      if (agora - primeiroPendente >= maxEspera) return;   // já esperou demais: deixa o envio marcado sair
      clearTimeout(timer);                                 // ainda alterando: adia (agrupa tudo num envio só)
    }
    timer = setTimeout(() => { timer = null; primeiroPendente = 0; enviar(); }, Math.max(0, Math.min(atraso, maxEspera - (agora - primeiroPendente))));
    if (timer && timer.unref) timer.unref();          // (Node/testes) não segura o processo
  }
  async function enviarUma(k){
    const e = await relerAparelho(k);
    if (!e || !e.pendente){ await rmPend(k); return; }
    if (e.apagar){
      await remoto.apagar(k);
      await fila(k, async () => { const a = await relerAparelho(k); if (a && a.ver === e.ver){ await apagarCache(k); await rmPend(k); } });
      return;
    }
    let valor = e.valor, base = e.base, sha = e.sha, mesclou = false;
    let res = await remoto.gravar(k, valor, sha);
    for (let t = 0; res && res.conflito && t < 5; t++){
      const r = await remoto.ler(k);
      const rv = r ? r.valor : undefined;
      const out = resolver ? resolver(k, base, valor, rv) : { valor };
      if (out.copiaDoRemoto !== undefined && opts.aoCopiar) await opts.aoCopiar(k, out.copiaDoRemoto);
      if (!igual(out.valor, valor)) mesclou = true;
      valor = out.valor; base = rv; sha = r ? r.sha : undefined;
      res = await remoto.gravar(k, valor, sha);
    }
    if (!res || !res.ok) throw Object.assign(new Error('GitHub não aceitou a gravação'), { rede: true });
    const final = valor, enviado = e.valor;
    await fila(k, async () => {
      const a = await relerAparelho(k);
      if (!a) return;
      if (a.ver === e.ver){ await gravarCache(k, { valor: final, base: final, sha: res.sha, pendente: false, ver: a.ver, em: Date.now() }); await rmPend(k); }
      else {
        // houve alteração aqui enquanto enviava: continua pendente, já sobre a versão nova do repositório
        const novo = (mesclou && resolver && !a.apagar) ? resolver(k, enviado, a.valor, final).valor : a.valor;
        await gravarCache(k, Object.assign({}, a, { valor: novo, base: final, sha: res.sha }));
      }
    });
    if (mesclou && opts.aoMesclar) try { opts.aoMesclar(k, enviado, final); } catch (err) {}
  }
  function enviar(){
    if (enviando) return enviando.then(() => (est.pendentes ? enviar() : undefined));
    enviando = (async () => {
      mudar({ enviando: true });
      try {
        const lista = await lerPend();
        for (const k of lista){
          try { await enviarUma(k); }
          catch (err){
            if (err && err.auth){ mudar({ erroChave: true }); return; }
            mudar({ offline: true });
            return;                                   // sem internet: tenta de novo mais tarde
          }
        }
        mudar({ offline: false, erroChave: false, ultimoEnvio: new Date().toISOString() });
      } finally {
        mudar({ enviando: false, pendentes: (await lerPend()).length });
      }
    })();
    const p = enviando;
    p.finally(() => { if (enviando === p) enviando = null; });
    return p;
  }

  /* começa sabendo quantas alterações ficaram pendentes da última vez */
  const pronto = lerPend().then(l => { mudar({ pendentes: l.length }); if (l.length) agendar(); });

  return {
    ler, gravar, apagar, enviar, pronto,
    estado: () => Object.assign({}, est),
    shaEmCache: async (k) => { const e = await relerAparelho(k); return e && !e.pendente && !e.apagar && e.sha ? e.sha : null; },
    temPendente: async (k) => { const e = await relerAparelho(k); return !!(e && e.pendente); },
    /* a cópia do aparelho está em dia? (alterado = quando o arquivo mudou pela última vez, se souber) */
    atualizado: async (k, alterado) => { const e = await relerAparelho(k); if (!e || e.apagar) return false; if (e.pendente) return true; return alterado == null ? true : (e.em || 0) >= alterado; },
  };
}

if (typeof module !== 'undefined' && module.exports) module.exports = { CriarSincronia };
else root.CriarSincronia = CriarSincronia;
})(typeof self !== 'undefined' ? self : this);
