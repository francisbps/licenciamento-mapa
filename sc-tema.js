/* Ponte Cívica PT · base comum, versão 1.3 (1/12/2026): tema claro ou escuro.
   Este ficheiro é o mesmo em Concursos PT, Voz Cidadã PT e Licenciamento PT: altere a cópia de referência
   e copie-a para os três. Carregue-o no <head>, depois de <meta name="theme-color"> e antes das folhas de
   estilo, para a página não piscar com o tema errado. O botão do tema é o elemento com id="btnTema".

   A regra é a mesma nos três sites:
   1. O site abre com o tema do aparelho (claro ou escuro).
   2. O botão muda o tema e a escolha fica guardada neste navegador. Voltar ao tema do aparelho apaga a
      escolha: o site volta a acompanhar o aparelho.
   3. Ao passar de um site para outro pelas ligações da faixa e do rodapé, o tema vai junto
      (?tema=claro, ?tema=escuro ou ?tema=auto no endereço, que o site de chegada lê e apaga). */
(function () {
  "use strict";
  var CHAVE = "pc-tema"; // "claro" ou "escuro"; sem valor, o site acompanha o aparelho ("auto")
  var SITES = /^https:\/\/(?:www\.)?(?:vozcidadapt\.com|concursospt\.com|licenciamentopt\.com|pontecivicapt\.com)(?:[\/?#]|$)/;
  var raiz = document.documentElement;
  var mq = window.matchMedia("(prefers-color-scheme: dark)");

  function ler() {
    try { var t = localStorage.getItem(CHAVE); return t === "claro" || t === "escuro" ? t : "auto"; } catch (e) { return "auto"; }
  }
  function guardar(t) {
    try { if (t === "auto") localStorage.removeItem(CHAVE); else localStorage.setItem(CHAVE, t); } catch (e) {}
  }

  // Chegada de outro site da Ponte Cívica PT: este site fica com o tema de lá.
  // O parâmetro sai sempre do endereço, para não ficar em ligações copiadas nem em favoritos.
  var m = /[?&]tema=(claro|escuro|auto)(?=&|$)/.exec(location.search);
  if (m) {
    if (SITES.test(document.referrer)) guardar(m[1]);
    try {
      var limpo = new URL(location.href);
      limpo.searchParams.delete("tema");
      history.replaceState(history.state, "", limpo.toString());
    } catch (e) {}
  }

  var escolha = ler();
  function escuro() { return escolha === "escuro" || (escolha === "auto" && mq.matches); }

  function aplicar() {
    if (escolha === "auto") raiz.removeAttribute("data-theme");
    else raiz.setAttribute("data-theme", escolha === "escuro" ? "dark" : "light");
    var cor = escuro() ? "#0b0f14" : "#16202c"; // a cor da faixa de cima (--sc-faixa em sc.css)
    var meta = document.querySelector('meta[name="theme-color"]');
    if (meta) meta.content = cor;
    var botao = document.getElementById("btnTema");
    if (botao) botao.textContent = escuro() ? "Claro" : "Escuro";
    // App do Concursos PT no telemóvel (Capacitor): a barra de estado acompanha a faixa.
    var cap = window.Capacitor, barra = cap && cap.Plugins && cap.Plugins.StatusBar;
    if (barra && cap.isNativePlatform()) {
      barra.setStyle({ style: "DARK" }).catch(function () {});
      if (cap.getPlatform() === "android") barra.setBackgroundColor({ color: cor }).catch(function () {});
    }
  }

  // "auto", "claro" ou "escuro". Usado também pelas preferências da conta no Concursos PT.
  function mudar(t) {
    escolha = t === "claro" || t === "escuro" ? t : "auto";
    guardar(escolha);
    aplicar();
    document.dispatchEvent(new Event("tema"));
  }
  window.temaAtual = function () { return escolha; };
  window.mudarTema = mudar;

  // O botão troca entre claro e escuro. Escolher o tema que o aparelho já tem é voltar a acompanhá-lo.
  function alternar() {
    var novo = escuro() ? "claro" : "escuro";
    mudar((novo === "escuro") === mq.matches ? "auto" : novo);
  }

  // As ligações para os outros sites levam o tema que está à vista neste.
  function levarTema(e) {
    var a = e.target && e.target.closest && e.target.closest("a[href]");
    if (!a || a.origin === location.origin || !SITES.test(a.href)) return;
    try {
      var u = new URL(a.href);
      u.searchParams.set("tema", escolha);
      a.href = u.toString();
    } catch (err) {}
  }
  ["pointerdown", "keydown", "contextmenu", "click"].forEach(function (tipo) {
    document.addEventListener(tipo, levarTema, true);
  });

  mq.addEventListener("change", aplicar);
  // A escolha feita noutro separador deste site chega aqui.
  window.addEventListener("storage", function (e) { if (e.key === CHAVE || e.key === null) { escolha = ler(); aplicar(); } });

  function ligarBotao() {
    var botao = document.getElementById("btnTema");
    if (botao) botao.addEventListener("click", alternar);
    aplicar();
  }
  aplicar();
  if (document.readyState === "loading") document.addEventListener("DOMContentLoaded", ligarBotao); else ligarBotao();
})();
