// Manuais e guias técnicos oficiais (Biblioteca > Manuais técnicos, e "Manuais úteis" no relatório de cada obra).
// Só entram ligações no site da própria entidade. Verificados a 12-12-2026.
// Campos: a = área; n = nome; e = entidade; d = para que serve; u = ligação;
//   t = tipos de obra onde ajuda (chaves de TIPOS em regras.js); c = condicionantes (chaves de COND, "pat" = património);
//   m = só para este concelho. Um manual aparece no relatório se o tipo da obra ou uma condicionante do local coincidir
//   (e, se tiver m, só nesse concelho).
(function () {
  const W = typeof window !== "undefined" ? window : globalThis;
  const EDIF = ["nova", "modular", "ampliacao", "reconstrucao", "usoObras", "legalizacao", "alteracoesObra"];
  const GRANDES = ["nova", "modular", "agricola", "ampliacao", "reconstrucao", "demolicao", "escavacao", "terreno", "urbanizacao", "loteamento"];
  const LOTES = ["loteamento", "altLoteamento", "urbanizacao", "destaque"];
  const EXTERIOR = ["fachada", "vaos", "cobertura", "equipamentos", "ampliacao", "demolicao", "reconstrucao", "anexo", "muro", "nova"];
  const OBRA_LX = ["conservacao", "interior", "fracoes", "acess", "fachada", "vaos", "cobertura", "equipamentos", "ampliacao", "reconstrucao", "nova", "modular", "anexo", "muro", "piscina", "usoObras"];

  W.MANUAIS = [
    // Incêndio
    { a: "Segurança contra incêndio", n: "Documentação de segurança contra incêndio em edifícios", e: "ANEPC", d: "Página com as notas técnicas de SCIE e outros documentos da ANEPC.", u: "https://prociv.gov.pt/pt/documentacao/?t=Inc%C3%AAndio+em+Edif%C3%ADcios", t: EDIF.concat(["uso"]) },
    { a: "Segurança contra incêndio", n: "Manual de procedimentos SCIE (versão 6.0)", e: "ANEPC", d: "Quando a ANEPC dá parecer, que documentos entregar e como correm as vistorias.", u: "https://prociv.gov.pt/media/h2ckni15/manual-procedimentos-scie_v60.pdf", t: EDIF.concat(["uso", "utilizacao"]) },
    { a: "Segurança contra incêndio", n: "Construir em espaço rural: quadro geral do DL 82/2021", e: "ANEPC", d: "Resumo das regras para edificar em áreas de perigosidade de incêndio rural e das faixas de gestão de combustível.", u: "https://prociv.gov.pt/media/ahofecar/dl-82-quadro-geral.pdf", c: ["incendio"], t: ["agricola"] },

    // Acessibilidades
    { a: "Acessibilidades", n: "Regime da acessibilidade (DL 163/2006, texto consolidado)", e: "Diário da República", d: "As normas técnicas de acessibilidade em anexo: rampas, elevadores, instalações sanitárias, percursos.", u: "https://diariodarepublica.pt/dr/legislacao-consolidada/decreto-lei/2006-108253479", t: ["acess", "nova", "ampliacao", "reconstrucao", "usoObras", "uso", "urbanizacao", "loteamento"] },

    // Energia
    { a: "Energia", n: "Sistema de Certificação Energética dos Edifícios (SCE)", e: "DGEG", d: "Quando é preciso pré-certificado e certificado energético, e regras do SCE.", u: "https://www.dgeg.gov.pt/en/vertical-areas/energy/energy-efficiency/sce-energy-certification-system-for-buildings", t: ["nova", "modular", "ampliacao", "reconstrucao", "utilizacao", "usoObras"] },

    // Ruído
    { a: "Ruído e acústica", n: "Ruído: requisitos e valores limite", e: "APA", d: "Limites de ruído em zonas sensíveis e mistas.", u: "https://apambiente.pt/ar-e-ruido/requisitos-e-valores-limite", c: ["zonamento_acustico"], t: ["nova", "usoObras", "uso"] },
    { a: "Ruído e acústica", n: "Guia prático para medições de ruído ambiente (2020)", e: "APA", d: "Como se mede o ruído para o projeto acústico e para atividades ruidosas.", u: "https://apambiente.pt/sites/default/files/_SNIAMB_Ar_Ruido/Ruido/Notas%20t%C3%A9cnicas%20e%20guias%20de%20Ru%C3%ADdo/GUIApraticoparamedicoesderuidoambiente_2020_2.pdf", c: ["zonamento_acustico"], t: ["usoObras", "uso"] },
    { a: "Ruído e acústica", n: "Guia da licença especial de ruído (2019)", e: "APA", d: "Obras ruidosas fora do horário permitido: quando pedir e como.", u: "https://apambiente.pt/sites/default/files/_SNIAMB_Ar_Ruido/Ruido/Notas%20t%C3%A9cnicas%20e%20guias%20de%20Ru%C3%ADdo/GuiaLER_versao1.1_jun2019.pdf", t: GRANDES },

    // Património
    { a: "Património", n: "Boas práticas para pedidos de parecer de salvaguarda (2020)", e: "Cultura Centro (hoje CCDR Centro)", d: "Quando é preciso parecer de património e como o pedir. Anterior à reorganização de 2024: hoje o parecer é do Património Cultural ou da CCDR.", u: "https://www.culturacentro.gov.pt/media/10101/guia-boas-praticas-salvaguarda_2020-0.pdf", c: ["pat", "patrimonio_mundial", "carta_patrimonio"] },
    { a: "Património", m: "Lisboa", n: "Pedido de parecer prévio de património: ficha de apoio (Lisboa e Vale do Tejo)", e: "CCDR LVT", d: "Como preencher o pedido de parecer sobre obras em imóveis classificados e zonas de proteção.", u: "https://www.ccdr-lvt.pt/wp-content/uploads/2026/07/UC-DPC_Formulario-PPP_Ficha-de-Apoio-ao-Preenchimento.pdf", c: ["pat", "patrimonio_mundial"] },

    // Água
    { a: "Água e domínio hídrico", n: "Guia de recursos hídricos (2014)", e: "APA", d: "Domínio hídrico, margens e quando é preciso título de utilização de recursos hídricos.", u: "https://apambiente.pt/sites/default/files/_SNIAMB_Agua/DLPC/Dominio_Hidrico/Guia_RH_setembro2014.pdf", c: ["hidrico", "albufeiras_aguas_publicas", "lagoas_lagos", "captacoes_agua_subterranea", "captacoes_agua_superficial", "estuarios_poe"] },
    { a: "Água e domínio hídrico", n: "Manual do SILiAmb: pedidos de utilização de recursos hídricos", e: "APA", d: "Passo a passo para pedir o título de utilização na plataforma da APA.", u: "https://apambiente.pt/sites/default/files/_SNIAMB_Agua/DRH/Licenciamento/UtilizacaoRH/Manual_SILiAmb_Out2012.pdf", c: ["hidrico", "albufeiras_aguas_publicas", "lagoas_lagos"] },

    // Território
    { a: "Território, REN e cartografia", n: "Comunicação prévia para ocupação de áreas da REN (2024)", e: "CCDR LVT", d: "Como corre o pedido para obras em Reserva Ecológica Nacional.", u: "https://www.ccdr-lvt.pt/wp-content/uploads/2024/09/18_OT-NP-CPrevias-REN_03SET2024.pdf", c: ["ren"] },
    { a: "Território, REN e cartografia", n: "Formulário de comunicação prévia em REN", e: "CCDR LVT", d: "Modelo do pedido à CCDR (Word).", u: "https://www.ccdr-lvt.pt/wp-content/uploads/2022/08/CCDRLVT-Formulario-Comunicacao-Previa-REN.docx", c: ["ren"] },
    { a: "Território, REN e cartografia", n: "Reserva Ecológica Nacional", e: "CCDR Centro", d: "O que é a REN, usos compatíveis e pedidos.", u: "https://www.ccdrc.pt/pt/areas-de-atuacao/fiscalizacao/areas-tematicas/reserva-ecologica-nacional", c: ["ren"] },
    { a: "Território, REN e cartografia", n: "Normas e especificações técnicas da cartografia topográfica", e: "DGT", d: "Regras do levantamento topográfico que se entrega com o projeto.", u: "https://www.dgterritorio.gov.pt/sites/default/files/ficheiros-cartografia/NormasEspecificacoesTecnicasCartTopV2.0.2.pdf", t: LOTES.concat(["nova"]) },
    { a: "Território, REN e cartografia", n: "Homologação de cartografia topográfica", e: "DGT", d: "Quando a cartografia tem de ser homologada e como.", u: "https://www.dgterritorio.gov.pt/sites/default/files/ficheiros-cartografia/HomCartTop.pdf", t: LOTES },
    { a: "Território, REN e cartografia", n: "Guia de ordenamento do território (2021)", e: "DGT", d: "Como se leem o PDM, os planos de urbanização e de pormenor e as suas plantas.", u: "https://pcgt.dgterritorio.gov.pt/sites/default/files/biblioteca/vff_v1_guia_dgt-ot_mar2021.pdf", c: ["pdm_planos_municipais"], t: LOTES },

    // Redes e estradas
    { a: "Redes e estradas", n: "Manual de ligações à rede elétrica (11.ª edição, 2025)", e: "E-REDES", d: "Como pedir a ligação à rede, prazos e custos.", u: "https://provedordocliente.e-redes.pt/Files/PDF/Manual_Ligacoes_a_Rede_Revisto_11_%20Edicao_2025_26Dez.pdf", t: ["nova", "modular", "ampliacao", "loteamento", "urbanizacao"] },
    { a: "Redes e estradas", n: "Documentos por tipo de ligação à rede (2026)", e: "E-REDES", d: "Lista de documentos para pedir a ligação.", u: "https://www.e-redes.pt/sites/eredes/files/2026-01/Documentacao%20necess%C3%A1ria%20por%20tipo%20de%20liga%C3%A7%C3%A3o%20%C3%A0%20rede_2026_0.pdf", t: ["nova", "modular", "loteamento", "urbanizacao"] },
    { a: "Redes e estradas", n: "Licenças para obras junto a estradas ou linhas de comboio", e: "Infraestruturas de Portugal (gov.pt)", d: "Pedido de parecer ou licença à IP para construir junto à rede nacional.", u: "https://www.gov.pt/servicos/pedir-licencas-e-autorizacoes-para-realizar-atividades-em-estradas-ou-linhas-de-comboio", c: ["estradas"] },

    // Espaço público
    { a: "Espaço público e vias", n: "Zonas residenciais e de coexistência (2020)", e: "ANSR / Universidade de Coimbra", d: "Desenho de ruas a 20 km/h: entradas, estacionamento, pavimentos, acesso de emergência.", u: "https://ansr.pt/sites/default/files/2026-07/manual-zonas-residenciais-e-coexistencia-2020.pdf", t: ["urbanizacao", "loteamento", "altLoteamento"] },

    // Resíduos
    { a: "Resíduos de obra e amianto", n: "Manual de implementação dos resíduos de construção e demolição", e: "APA", d: "Como gerir os resíduos de construção e demolição (RCD) em obra.", u: "https://apambiente.pt/sites/default/files/_Residuos/FluxosEspecificosResiduos/RCD/manual_implementacao_rcd.pdf", t: GRANDES },
    { a: "Resíduos de obra e amianto", n: "Modelo do plano de prevenção e gestão de RCD (2026)", e: "APA", d: "Modelo do plano de resíduos que acompanha o projeto (documento editável).", u: "https://apambiente.pt/sites/default/files/_Residuos/FluxosEspecificosResiduos/RCD/mod_ppgrcd_2026.odt", t: GRANDES },
    { a: "Resíduos de obra e amianto", n: "Perguntas frequentes sobre RCD", e: "APA", d: "Dúvidas comuns sobre resíduos de construção e demolição.", u: "https://apambiente.pt/sites/default/files/_Residuos/FluxosEspecificosResiduos/RCD/faq_rcd.pdf", t: GRANDES },
    { a: "Resíduos de obra e amianto", n: "Amianto: a quem recorrer", e: "APA", d: "Entidades e passos para remover materiais com amianto (ex.: coberturas de fibrocimento).", u: "https://apambiente.pt/sites/default/files/_Residuos/FluxosEspecificosResiduos/RCD/quem_contatar_amianto_julho_2021.pdf", t: ["demolicao", "cobertura", "reconstrucao", "conservacao"] },

    // Câmaras
    { a: "Câmaras municipais", m: "Lisboa", n: "Lisboa: comunicação prévia de obras de edificação", e: "Câmara Municipal de Lisboa", d: "Documentos e passos na câmara.", u: "https://informacoeseservicos.lisboa.pt/servicos/detalhe/obras-de-edificacao-comunicacao-previa", t: OBRA_LX },
    { a: "Câmaras municipais", m: "Lisboa", n: "Lisboa: licença de obras de edificação", e: "Câmara Municipal de Lisboa", d: "Documentos e passos na câmara.", u: "https://informacoeseservicos.lisboa.pt/servicos/detalhe/obras-de-edificacao-licenca", t: OBRA_LX },
    { a: "Câmaras municipais", m: "Lisboa", n: "Lisboa: legalização de obras", e: "Câmara Municipal de Lisboa", d: "Como legalizar obras feitas sem controlo prévio.", u: "https://informacoeseservicos.lisboa.pt/servicos/detalhe/legalizacao-de-obras", t: ["legalizacao"] },
    { a: "Câmaras municipais", m: "Lisboa", n: "Lisboa: ocupação da via pública para obras", e: "Câmara Municipal de Lisboa", d: "Andaimes, tapumes e contentores na via pública.", u: "https://informacoeseservicos.lisboa.pt/servicos/detalhe/ocupacao-da-via-publica-obras-sujeitas-a-controlo-previo", t: EXTERIOR.concat(["reconstrucao", "escavacao"]) },
    { a: "Câmaras municipais", m: "Lisboa", n: "Lisboa: execução antecipada (demolição, escavação, contenção)", e: "Câmara Municipal de Lisboa", d: "Começar estes trabalhos antes da licença final.", u: "https://informacoeseservicos.lisboa.pt/servicos/detalhe/execucao-antecipada-de-trabalhos-demolicao-escavacao-e-contencao-periferica", t: ["escavacao", "demolicao"] },
    { a: "Câmaras municipais", m: "Lisboa", n: "Lisboa: documentos para a autorização de utilização", e: "Câmara Municipal de Lisboa", d: "Lista de documentos depois de uma obra com controlo prévio.", u: "https://informacoeseservicos.lisboa.pt/fileadmin/informacoes_servicos/pedidos/urbanismo/Listas_documentos/LD_utilizacao_apos_controlo_previo.pdf", t: ["utilizacao", "uso", "usoObras"] },
    { a: "Câmaras municipais", m: "Porto", n: "Porto: regulamento do PDM (versão integral, 2025)", e: "Câmara Municipal do Porto", d: "As regras do Plano Diretor Municipal do Porto num só documento.", u: "https://pdm.cm-porto.pt/documents/131/Reg_Integral2025.pdf", t: ["*"] },
    { a: "Câmaras municipais", m: "Sines", n: "Sines: regulamento municipal de urbanização e edificação", e: "Câmara Municipal de Sines", d: "Regras municipais de obra (versão com alterações).", u: "https://www.sines.pt/cmsines/uploads/writer_file/document/758/RMEU_-_Vers_o_com_Altera__es.pdf", t: ["*"] },
    { a: "Câmaras municipais", m: "Sines", n: "Sines: regulamento do Plano de Urbanização", e: "Câmara Municipal de Sines", d: "Regras do plano de urbanização da cidade (republicação).", u: "https://www.sines.pt/cmsines/uploads/document/file/12025/republicacao_do_regulamento_do_plano_de_urbanizacao_de_sines.pdf", t: ["*"] },
  ];

  // Manuais que se aplicam a uma obra (tipo de obra, condicionantes do local e concelho).
  const norm = (x) => (x || "").normalize("NFD").replace(/[̀-ͯ]/g, "").toLowerCase().trim();
  W.manuaisDaObra = function (tipo, conds, concelho) {
    const c = norm(concelho);
    return W.MANUAIS.filter((m) => {
      if (m.m && norm(m.m) !== c) return false;
      const porTipo = (m.t || []).includes("*") || (m.t || []).includes(tipo);
      const porCond = (m.c || []).some((k) => conds[k]);
      return porTipo || porCond;
    });
  };
  if (typeof module !== "undefined") module.exports = { MANUAIS: W.MANUAIS, manuaisDaObra: W.manuaisDaObra };
})();
