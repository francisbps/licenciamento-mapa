// Acompanhamento do processo de cada obra: fases, prazos e estado.
// Lógica pura (sem ecrã), usada pela app (index.html) e pelos testes (testes/acompanhamento.test.js).
// Base: RJUE na redação do DL 108/2026. Prazos em dias úteis (art. 87.º do CPA): não conta o dia
// do facto, nem sábados, domingos e feriados nacionais. Prazos em meses ou anos contam-se no
// calendário e, se acabarem em dia não útil, passam para o dia útil seguinte.
// Feriados municipais não entram: o aviso no ecrã pede para confirmar.
//
// Dados guardados em cada obra (state.acomp):
//   d:   { fase: "AAAA-MM-DD" }  data em que a fase aconteceu
//   na:  { fase: 1 }             fase que não se aplica a esta obra
//   par: { k: { p: data do pedido, r: data da resposta, s: "fav" | "cond" | "desf" } }  um por entidade
//   proc: n.º do processo na câmara;  notas: texto livre
(function (root) {
  "use strict";

  // ---------- Datas ----------
  const ISO = (d) => d.getUTCFullYear() + "-" + String(d.getUTCMonth() + 1).padStart(2, "0") + "-" + String(d.getUTCDate()).padStart(2, "0");
  const DT = (s) => { const [a, m, d] = s.split("-").map(Number); return new Date(Date.UTC(a, m - 1, d)); };
  const valida = (s) => typeof s === "string" && /^\d{4}-\d{2}-\d{2}$/.test(s) && !isNaN(DT(s));
  function pascoa(a) {
    const b = a % 19, c = Math.floor(a / 100), d = a % 100, e = Math.floor(c / 4), f = c % 4, g = Math.floor((c + 8) / 25), h = Math.floor((c - g + 1) / 3);
    const i = (19 * b + c - e - h + 15) % 30, k = Math.floor(d / 4), l = d % 4, m = (32 + 2 * f + 2 * k - i - l) % 7, n = Math.floor((b + 11 * i + 22 * m) / 451);
    const mes = Math.floor((i + m - 7 * n + 114) / 31), dia = ((i + m - 7 * n + 114) % 31) + 1;
    return new Date(Date.UTC(a, mes - 1, dia));
  }
  const cacheF = {};
  // Feriados nacionais obrigatórios (Código do Trabalho, art. 234.º).
  function feriados(a) {
    if (cacheF[a]) return cacheF[a];
    const p = pascoa(a), mais = (n) => ISO(new Date(p.getTime() + n * 864e5));
    const fixos = ["01-01", "04-25", "05-01", "06-10", "08-15", "10-05", "11-01", "12-01", "12-08", "12-25"].map((x) => a + "-" + x);
    return (cacheF[a] = new Set([...fixos, mais(-2), mais(0), mais(60)]));
  }
  function util(s) { const d = DT(s), w = d.getUTCDay(); return w !== 0 && w !== 6 && !feriados(d.getUTCFullYear()).has(s); }
  const diaSeg = (s) => ISO(new Date(DT(s).getTime() + 864e5));
  // n dias úteis depois de s (não conta o próprio dia).
  function somaUteis(s, n) { let x = s; for (let i = 0; i < n;) { x = diaSeg(x); if (util(x)) i++; } return x; }
  // Dias úteis depois de a, até b inclusive.
  function uteisEntre(a, b) { let n = 0; for (let x = a; x < b;) { x = diaSeg(x); if (util(x)) n++; } return n; }
  function proxUtil(s) { let x = s; while (!util(x)) x = diaSeg(x); return x; }
  function somaMeses(s, n) {
    const d = DT(s), a = d.getUTCFullYear(), m = d.getUTCMonth() + n, dia = d.getUTCDate();
    const ult = new Date(Date.UTC(a, m + 1, 0)).getUTCDate();
    return proxUtil(ISO(new Date(Date.UTC(a, m, Math.min(dia, ult)))));
  }
  function soma(s, pr) { return pr.u === "m" ? somaMeses(s, pr.n) : somaUteis(s, pr.n); }
  const maxD = (...xs) => xs.filter(Boolean).sort().pop() || null;
  const hojeISO = () => { const d = new Date(); return d.getFullYear() + "-" + String(d.getMonth() + 1).padStart(2, "0") + "-" + String(d.getDate()).padStart(2, "0"); };

  // ---------- Fases de cada procedimento ----------
  // Campos: id, t (nome), d (o que é), b (base legal), q (quem: voce | camara | entidades),
  //   opc (só se acontecer), se (aparece só se a fase indicada aconteceu), na (pode não se aplicar),
  //   pr { n, u: "du" | "m" } prazo, de(D) data a partir da qual conta, dl (o que acontece se passar),
  //   lei (a câmara não respondeu no prazo: a fase conta como concluída, com este efeito).
  const SENTIDOS = [["fav", "Favorável"], ["cond", "Favorável condicionado"], ["desf", "Desfavorável"]];

  const F = {
    corrPed: { id: "corrPed", t: "A câmara pediu correções ao pedido", d: "Convite para corrigir ou completar o pedido (aperfeiçoamento). Só pode fazê-lo uma vez, dentro dos 20 dias do saneamento.", b: "art. 11.º, n.º 2, al. a)", q: "camara", opc: true },
    corrEnt: { id: "corrEnt", se: "corrPed", t: "Correções entregues", d: "Entregue o que foi pedido. Enquanto não entrega, o prazo do saneamento fica suspenso.", b: "art. 11.º, n.º 3", q: "voce", pr: { n: 10, u: "du" }, de: (D) => D("corrPed"), dl: "Sem entrega no prazo, o pedido é rejeitado liminarmente." },
    san: { id: "san", t: "Saneamento e apreciação liminar", d: "A câmara verifica se o pedido está bem instruído.", b: "art. 11.º", q: "camara", pr: { n: 20, u: "du" }, de: (D) => D("sub"),
      lei: "Sem notificação no prazo, o pedido considera-se bem instruído e o prazo de decisão já não pode ser alargado (art. 11.º, n.º 5)." },
    par: { id: "par", tipo: "pareceres", t: "Pareceres das entidades", d: "Cada entidade tem 20 dias desde que recebe o processo. Registe a data do pedido e a da resposta.", b: "art. 13.º, n.os 5 e 6", q: "entidades", pr: { n: 20, u: "du" },
      lei: "Sem resposta no prazo, conta como concordância da entidade (art. 13.º, n.º 6)." },
    audPed: { id: "audPed", t: "A câmara comunicou a intenção de indeferir", d: "Audiência prévia: a câmara diz porque pretende indeferir e dá-lhe prazo para responder.", b: "art. 24.º-A; arts. 121.º e 122.º CPA", q: "camara", opc: true },
    audEnt: { id: "audEnt", se: "audPed", t: "Resposta à audiência prévia entregue", d: "Pode responder por escrito e entregar, uma única vez, alterações que corrijam o que está mal.", b: "art. 24.º-A; art. 122.º CPA", q: "voce", pr: { n: 10, u: "du" }, de: (D) => D("audPed"), dl: "Confirme na notificação o prazo dado pela câmara (pelo menos 10 dias úteis)." },
    taxas: { id: "taxas", t: "Taxas pagas", d: "Autoliquidação. Com o requerimento e a notificação do deferimento, o comprovativo é o título da obra.", b: "arts. 4.º-A e 71.º, n.º 2", q: "voce", pr: { n: 12, u: "m" }, dl: "Sem pagamento no prazo de um ano, o título caduca." },
    comIni: { id: "comIni", t: "Comunicação de início dos trabalhos", d: "À câmara, até 5 dias antes de começar, com o empreiteiro e os diretores de obra e de fiscalização. Afixe o aviso da obra.", b: "art. 80.º-A", q: "voce", na: true },
    ini: { id: "ini", t: "Início da obra", d: "Registe o dia em que a obra começou.", b: "art. 71.º, n.º 3, al. a)", q: "voce", pr: { n: 12, u: "m" }, de: (D) => D("taxas"), dl: "Se a obra não começar em 12 meses, o título caduca." },
    fim: { id: "fim", t: "Obra concluída", d: "No prazo fixado no título, contado do pagamento das taxas. Se precisar de mais tempo, peça a prorrogação antes de acabar o prazo.", b: "arts. 58.º e 71.º, n.º 3, al. d)", q: "voce" },
    util: { id: "util", t: "Comunicação prévia de utilização", d: "Se a obra se destina a uma nova utilização: com o termo do diretor de obra. Pode usar o edifício logo depois de submeter.", b: "art. 62.º-A", q: "voce", na: true },
    elemPed: { id: "elemPed", t: "A câmara pediu elementos em falta", d: "Só pode pedir uma vez.", b: "art. 35.º, n.º 9", q: "camara", opc: true },
    elemEnt: { id: "elemEnt", se: "elemPed", t: "Elementos entregues", d: "Entregue o que foi pedido.", b: "art. 35.º, n.º 9", q: "voce", pr: { n: 10, u: "du" }, de: (D) => D("elemPed"), dl: "Sem entrega no prazo, a comunicação é considerada inepta." },
  };
  const C = (k, mais) => Object.assign({}, F[k], mais || {});

  function fases(p, ctx) {
    ctx = ctx || {};
    const ents = ctx.ents || [];
    const edif = !["loteamento", "altLoteamento", "urbanizacao", "terreno"].includes(ctx.tipoSel);
    const par = ents.length ? [C("par", { ents })] : [];
    if (p === "lic") {
      const L = [
        { id: "prep", t: "Projeto pronto para entregar", d: edif ? "Arquitetura com os termos de responsabilidade. As especialidades podem ir já ou depois." : "Com os elementos da portaria de instrução.", b: "art. 9.º", q: "voce" },
        { id: "sub", t: "Pedido de licenciamento submetido", d: "Na plataforma eletrónica ou no portal da câmara. Guarde o comprovativo e o número do processo.", b: "arts. 4.º, n.º 2, e 9.º", q: "voce" },
        F.corrPed, F.corrEnt, F.san, ...par,
      ];
      if (edif) L.push(
        { id: "arq", t: "Projeto de arquitetura aprovado", d: "A câmara aprecia a arquitetura. Conta do fim do saneamento ou do último parecer.", b: "art. 20.º, n.º 3", q: "camara", pr: { n: 30, u: "du" }, de: (D) => maxD(D("san"), D("par"), D("audEnt")),
          dl: "A câmara passou o prazo. Pode reclamar; na decisão final há deferimento tácito se a câmara não decidir a tempo." },
        { id: "esp", t: "Especialidades entregues", d: "Se não foram com o pedido. Se já as entregou, registe a data da entrega.", b: "art. 20.º, n.os 4 a 6", q: "voce", pr: { n: 6, u: "m" }, de: (D) => D("arq"),
          dl: "Sem entrega, o processo fica suspenso até 6 meses e depois caduca. Pode pedir prorrogação até 3 meses, antes de acabar o prazo." });
      L.push(F.audPed, F.audEnt,
        { id: "dec", t: "Deliberação final da câmara", d: edif ? "Conta da entrega das especialidades (ou da aprovação da arquitetura, se as especialidades foram com o pedido)." : "Conta do fim do saneamento ou do último parecer.",
          b: "art. 23.º", q: "camara", pr: { n: edif ? 20 : ctx.tipoSel === "loteamento" || ctx.tipoSel === "altLoteamento" ? 45 : 30, u: "du" },
          de: edif ? (D) => D("audEnt") || (D("esp") && D("arq") ? maxD(D("esp"), D("arq")) : null) : (D) => D("audEnt") || maxD(D("san"), D("par")),
          lei: "Deferimento tácito: o comprovativo da submissão, com o requerimento e as taxas pagas, é o título da obra (arts. 4.º-A, n.º 2, e 23.º)." },
        C("taxas", { de: (D) => D("dec") }), F.comIni, F.ini, F.fim, F.util);
      return L;
    }
    if (p === "cp") return [
      { id: "prep", t: "Projeto completo pronto", d: "Arquitetura, especialidades e termos de responsabilidade.", b: "art. 35.º", q: "voce" },
      ...par.map((x) => Object.assign({}, x, { d: "Na comunicação prévia, junte os pareceres ao processo: peça-os antes de submeter. Registe a data do pedido e a da resposta." })),
      { id: "sub", t: "Comunicação prévia submetida", d: "Na plataforma eletrónica ou no portal da câmara.", b: "arts. 4.º, n.º 4, 34.º e 35.º", q: "voce" },
      C("taxas", { d: "Autoliquidação. Com o comprovativo da submissão, é o título da obra e pode começar.", b: "arts. 34.º, n.º 2, e 71.º, n.º 2", de: (D) => D("sub") }),
      F.elemPed, F.elemEnt, F.comIni, F.ini, F.fim, F.util,
    ];
    if (p === "isento" || p === "isentoTermo") return [
      ...(p === "isentoTermo" ? [{ id: "estab", t: "Projeto de estabilidade e termo de responsabilidade", d: "Feitos por técnico habilitado. Seguem com a comunicação de início dos trabalhos.", b: "art. 6.º, n.º 1, al. b)", q: "voce" }] : []),
      { id: "emp", t: "Empreiteiro contratado", d: "Com alvará ou certificado IMPIC adequado ao valor e seguro de acidentes de trabalho.", b: "Lei 41/2015", q: "voce" },
      C("comIni"),
      C("ini", { de: (D) => D("comIni"), b: "art. 80.º-A", dl: "A comunicação caduca se a obra não começar num ano." }),
      C("fim", { d: "Guarde as guias de resíduos, fotografias e faturas.", b: "" }),
    ];
    if (p === "cpPrazo") return [
      { id: "prep", t: "Termo de responsabilidade e certificado energético", d: "O termo é assinado por quem pode ser autor de projeto de arquitetura.", b: "art. 63.º", q: "voce" },
      { id: "sub", t: "Comunicação prévia com prazo submetida", d: "Na plataforma eletrónica ou no portal da câmara.", b: "arts. 62.º-B e 63.º", q: "voce" },
      { id: "vistPed", t: "A câmara marcou vistoria", d: "Só nos 10 dias seguintes à comunicação, se houver indícios sérios de que o edifício não é idóneo.", b: "art. 64.º", q: "camara", opc: true },
      { id: "vist", se: "vistPed", t: "Vistoria realizada", d: "Se a vistoria exigir obras, depois de feitas há nova vistoria.", b: "art. 65.º", q: "camara", pr: { n: 15, u: "du" }, de: (D) => D("vistPed"), dl: "A vistoria passou o prazo. Se a nova vistoria não for feita em 10 dias, pode usar o imóvel." },
      { id: "uso", t: "Pode usar o imóvel", d: "Sem rejeição nem vistoria nos 10 dias, pode iniciar a utilização.", b: "art. 64.º, n.º 1", q: "camara", pr: { n: 10, u: "du" }, de: (D) => D("vist") || (D("vistPed") ? null : D("sub")),
        lei: "Passaram 10 dias sem rejeição nem vistoria: pode usar o imóvel (art. 64.º, n.º 1)." },
    ];
    if (p === "cpUtil") return [
      { id: "prep", t: "Termo do diretor de obra, telas finais e certificado energético", d: "O termo declara que a obra está conforme o projeto.", b: "art. 62.º-A", q: "voce" },
      { id: "sub", t: "Comunicação prévia de utilização submetida", d: "Pode usar o edifício logo depois de submeter.", b: "art. 62.º-A, n.º 2", q: "voce" },
      F.elemPed, C("elemEnt", { dl: "Confirme na notificação as consequências de não entregar." }),
    ];
    return [
      { id: "prep", t: "Elementos reunidos", d: "Os indicados nos documentos do relatório.", b: "", q: "voce" },
      { id: "sub", t: "Pedido entregue na câmara", d: "Guarde o comprovativo e o número do processo.", b: "", q: "voce" },
      { id: "resp", t: "Resposta da câmara recebida", d: "Se a resposta tardar, pode pedir informação sobre o andamento do processo.", b: "art. 82.º CPA", q: "camara" },
    ];
  }

  // ---------- Estado de cada fase numa data ----------
  const ESTADOS = { feito: "Feito", lei: "Concluído por lei", agora: "Em curso", atraso: "Prazo passou", futuro: "Por fazer", na: "Não se aplica", talvez: "Só se acontecer" };

  function estado(p, ctx, A, hoje) {
    A = A || {}; hoje = valida(hoje) ? hoje : hojeISO();
    const dd = A.d || {}, na = A.na || {}, pp = A.par || {};
    const lista = fases(p, ctx), res = {};
    const D = (id) => (res[id] && res[id].data) || null;
    const linhas = [];
    for (const f of lista) {
      const L = Object.assign({ f }, { id: f.id });
      if (f.se && !valida(dd[f.se])) continue;
      if (na[f.id]) { L.est = "na"; L.fim = true; linhas.push(L); res[f.id] = L; continue; }
      if (f.tipo === "pareceres") {
        // Um prazo por entidade: a fase acaba com a última resposta ou o último prazo, o que vier primeiro em cada uma.
        L.ents = f.ents.map((e) => {
          const x = pp[e.k] || {}, E = { k: e.k, ent: e.ent, p: valida(x.p) ? x.p : "", r: valida(x.r) ? x.r : "", s: x.s || "" };
          if (E.p) E.limite = somaUteis(E.p, f.pr.n);
          E.fimData = E.r && E.limite ? (E.r < E.limite ? E.r : E.limite) : E.r || (E.limite && E.limite < hoje ? E.limite : "");
          E.est = E.r ? "feito" : !E.p ? "futuro" : E.limite < hoje ? "lei" : "agora";
          return E;
        });
        const todas = L.ents.every((E) => E.fimData);
        L.data = todas ? maxD(...L.ents.map((E) => E.fimData)) : null;
        L.est = todas ? (L.ents.some((E) => E.est === "lei") ? "lei" : "feito") : L.ents.some((E) => E.p) ? "agora" : "futuro";
        L.fim = todas;
        L.limite = L.ents.filter((E) => !E.r && E.limite).map((E) => E.limite).sort()[0] || null;
        L.desf = L.ents.some((E) => E.s === "desf");
        linhas.push(L); res[f.id] = L; continue;
      }
      const feito = valida(dd[f.id]) ? dd[f.id] : null;
      // Início da contagem e prazo.
      if (f.pr && f.de) {
        let base = f.de(D);
        if (base) {
          L.desde = base;
          L.limite = soma(base, f.pr);
          // Saneamento: suspenso entre o pedido de correções e a entrega.
          if (f.id === "san" && valida(dd.corrPed)) {
            const usados = uteisEntre(base, dd.corrPed);
            L.limite = valida(dd.corrEnt) ? somaUteis(dd.corrEnt, Math.max(0, f.pr.n - usados)) : null;
            if (!L.limite) L.suspenso = true;
          }
        }
      }
      if (feito) { L.data = feito; L.est = "feito"; L.fim = true; if (L.limite && feito > L.limite) L.tarde = true; }
      else if (f.opc) { L.est = "talvez"; }
      else if (L.limite && L.limite < hoje && f.lei) { L.data = L.limite; L.est = "lei"; L.fim = true; }
      else if (L.limite && L.limite < hoje) { L.est = "atraso"; }
      else L.est = "futuro";
      linhas.push(L); res[f.id] = L;
    }
    // Fase atual: a primeira que não acabou (as que só contam se acontecerem ficam de fora).
    const conta = linhas.filter((L) => !L.f.opc && L.est !== "na");
    const atual = conta.find((L) => !L.fim) || null;
    if (atual && atual.est === "futuro") atual.est = "agora";
    // Fases com prazo a correr para a câmara (ex.: saneamento enquanto aguarda) também ficam "em curso".
    linhas.forEach((L) => { if (L.est === "futuro" && L.limite && L.desde && L.desde <= hoje && L !== atual && !L.f.opc) L.est = "agora"; });
    const feitas = conta.filter((L) => L.fim).length;
    // Próximos prazos (para o resumo e para o calendário).
    const prazos = [];
    linhas.forEach((L) => {
      if (L.fim || L.f.opc) return;
      if (L.ents) L.ents.forEach((E) => { if (!E.r && E.limite && E.limite >= hoje) prazos.push({ id: L.id, t: "Parecer: " + E.ent.split(" (")[0], data: E.limite, q: "entidades" }); });
      else if (L.limite && L.limite >= hoje) prazos.push({ id: L.id, t: L.f.t, data: L.limite, q: L.f.q });
    });
    prazos.sort((a, b) => (a.data < b.data ? -1 : 1));
    return { linhas, atual, feitas, total: conta.length, prazos, hoje, comecou: linhas.some((L) => L.data && L.est !== "lei") };
  }

  // Calendário (.ics) com os prazos que ainda estão por cumprir.
  function ics(titulo, prazos) {
    const esc = (s) => String(s).replace(/[\\;,]/g, (c) => "\\" + c).replace(/\n/g, "\\n");
    const agora = new Date().toISOString().replace(/[-:]/g, "").replace(/\.\d+Z$/, "Z");
    const ev = prazos.map((x, i) => ["BEGIN:VEVENT", "UID:" + x.data + "-" + x.id + "-" + i + "@licenciamentopt.com", "DTSTAMP:" + agora,
      "DTSTART;VALUE=DATE:" + x.data.replace(/-/g, ""), "DTEND;VALUE=DATE:" + diaSeg(x.data).replace(/-/g, ""),
      "SUMMARY:" + esc("Prazo: " + x.t + " · " + titulo), "DESCRIPTION:" + esc("Licenciamento PT. Prazo estimado: confirme na câmara."), "END:VEVENT"].join("\r\n"));
    return ["BEGIN:VCALENDAR", "VERSION:2.0", "PRODID:-//Licenciamento PT//PT", "CALSCALE:GREGORIAN", ...ev, "END:VCALENDAR", ""].join("\r\n");
  }

  const Acomp = { feriados, util, somaUteis, uteisEntre, somaMeses, pascoa, fases, estado, ics, ESTADOS, SENTIDOS, valida, hojeISO };
  if (typeof module !== "undefined" && module.exports) module.exports = Acomp;
  else root.Acomp = Acomp;
})(typeof window !== "undefined" ? window : globalThis);
