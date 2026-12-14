// Prazos do acompanhamento do processo. Corre com: node testes/acompanhamento.test.js
const path = require("path");
const A = require(path.join(__dirname, "..", "acompanhamento.js"));
let falhas = 0, n = 0;
function igual(nome, obtido, esperado) {
  n++;
  if (JSON.stringify(obtido) !== JSON.stringify(esperado)) { falhas++; console.log("FALHOU  " + nome + "\n   obtido:   " + JSON.stringify(obtido) + "\n   esperado: " + JSON.stringify(esperado)); }
  else console.log("ok      " + nome);
}
const ENT = [{ k: "patrimonio", ent: "Património Cultural, I.P. (ou a CCDR)" }];
const est = (p, A_, hoje, ctx) => A.estado(p, Object.assign({ tipoSel: "nova", ents: [] }, ctx || {}), A_, hoje);
const L = (r, id) => r.linhas.find((x) => x.id === id);

// Datas
igual("Páscoa 2027 é a 28 de março", A.pascoa(2027).toISOString().slice(0, 10), "2027-03-28");
igual("Sexta-feira Santa 2027 é feriado", A.util("2027-03-26"), false);
igual("Corpo de Deus 2027 (27 de maio) é feriado", A.util("2027-05-27"), false);
igual("8 de dezembro não é dia útil", A.util("2026-12-08"), false);
igual("20 dias úteis a partir de 14-12-2026 (passa Natal e Ano Novo)", A.somaUteis("2026-12-14", 20), "2027-01-13");
igual("10 dias úteis a partir de sexta, 4-12-2026 (passa 8 de dezembro)", A.somaUteis("2026-12-04", 10), "2026-12-21");
igual("12 meses que acabam num sábado passam para segunda", A.somaMeses("2026-01-04", 12), "2027-01-04");
igual("6 meses desde 31 de agosto acabam no último dia de fevereiro (dia útil seguinte)", A.somaMeses("2026-08-31", 6), "2027-03-01");

// Licenciamento: saneamento sem notificação conta como bem instruído
let r = est("lic", { d: { prep: "2026-11-02", sub: "2026-11-02" } }, "2026-12-14");
igual("Saneamento: prazo de 20 dias úteis (1 de dezembro é feriado)", L(r, "san").limite, "2026-11-30");
igual("Saneamento sem notificação: concluído por lei", L(r, "san").est, "lei");
igual("Fase atual passa à aprovação da arquitetura", r.atual.id, "arq");
igual("Arquitetura: 30 dias úteis desde o fim do saneamento", L(r, "arq").limite, "2027-01-15");

// Saneamento suspenso enquanto há correções por entregar
r = est("lic", { d: { prep: "2026-11-02", sub: "2026-11-02", corrPed: "2026-11-09" } }, "2026-11-20");
igual("Com correções pedidas, aparece a fase de entrega", !!L(r, "corrEnt"), true);
igual("Entrega das correções: 10 dias úteis", L(r, "corrEnt").limite, "2026-11-23");
igual("Saneamento suspenso", L(r, "san").suspenso, true);
r = est("lic", { d: { prep: "2026-11-02", sub: "2026-11-02", corrPed: "2026-11-09", corrEnt: "2026-11-16" } }, "2026-11-20");
igual("Saneamento retoma com os dias que faltavam (5 usados, 15 restantes)", L(r, "san").limite, "2026-12-09");

// Pareceres: sem resposta em 20 dias conta como concordância
r = est("lic", { d: { prep: "2026-10-01", sub: "2026-10-01" }, par: { patrimonio: { p: "2026-10-05" } } }, "2026-12-14", { ents: ENT });
igual("Parecer: prazo de 20 dias úteis", L(r, "par").ents[0].limite, "2026-11-02");
igual("Parecer sem resposta: concordância por lei", L(r, "par").est, "lei");
igual("Arquitetura conta do último parecer (o mais tarde entre parecer e saneamento)", L(r, "arq").desde, "2026-11-02");

// Decisão final: deferimento tácito
r = est("lic", { d: { prep: "2026-06-01", sub: "2026-06-01", arq: "2026-08-03", esp: "2026-09-01" } }, "2026-12-14");
igual("Decisão: 20 dias úteis desde as especialidades", L(r, "dec").limite, "2026-09-29");
igual("Sem decisão no prazo: deferimento tácito", L(r, "dec").est, "lei");
igual("Taxas: um ano desde o deferimento tácito", L(r, "taxas").limite, "2027-09-29");
igual("Fase atual: pagar as taxas", r.atual.id, "taxas");

// Especialidades entregues com o pedido: a decisão conta da aprovação da arquitetura
r = est("lic", { d: { prep: "2026-06-01", sub: "2026-06-01", esp: "2026-06-01", arq: "2026-08-03" } }, "2026-08-04");
igual("Decisão conta da arquitetura", L(r, "dec").desde, "2026-08-03");

// Loteamento: 45 dias desde o saneamento
r = est("lic", { d: { prep: "2026-11-02", sub: "2026-11-02" } }, "2026-11-03", { tipoSel: "loteamento" });
igual("Loteamento não tem fase de arquitetura", !!L(r, "arq"), false);
igual("Loteamento: 45 dias úteis", L(r, "dec").f.pr.n, 45);

// Comunicação prévia
r = est("cp", { d: { prep: "2026-10-01", sub: "2026-10-01", taxas: "2026-10-05" } }, "2026-12-14");
igual("CP: início da obra até 12 meses depois das taxas (5 de outubro é feriado)", L(r, "ini").limite, "2027-10-06");
igual("CP: fase atual é a comunicação de início", r.atual.id, "comIni");
igual("CP: pedido de elementos só se acontecer", L(r, "elemPed").est, "talvez");

// Comunicação prévia com prazo: 10 dias sem vistoria
r = est("cpPrazo", { d: { prep: "2026-12-01", sub: "2026-12-01" } }, "2026-12-30");
igual("Utilização: pode usar 10 dias úteis depois", L(r, "uso").limite, "2026-12-16");
igual("Utilização: concluído por lei", L(r, "uso").est, "lei");
igual("Processo terminado", r.atual, null);

// Fase que não se aplica
r = est("isento", { d: { emp: "2026-12-01" }, na: { comIni: 1 } }, "2026-12-14", { tipoSel: "conservacao" });
igual("Comunicação de início marcada como não aplicável", L(r, "comIni").est, "na");
igual("Contagem do progresso ignora fases não aplicáveis", [r.feitas, r.total], [1, 3]);

// Calendário
const cal = A.ics("Obra teste", [{ id: "san", t: "Saneamento", data: "2027-01-13", q: "camara" }]);
igual("Calendário tem o evento no dia certo", /DTSTART;VALUE=DATE:20270113/.test(cal), true);

console.log(`\n${n - falhas} de ${n} verificações certas.`);
if (falhas) process.exit(1);
