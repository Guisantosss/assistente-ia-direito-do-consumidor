const MAXIMO = 3000;
const $ = (id) => document.getElementById(id);
const formulario = $("caso");
const relato = $("relato");
const resultado = $("resultado");
/** A última busca, para uma nova tentativa não gastar outra. */
let busca = { relato: null };
/** Muda quando a pessoa sai da espera, para uma resposta atrasada não abrir por cima. */
let vez = 0;

/** O começo do texto e o que vale contar em cada tipo de problema. */
const TIPOS = {
  defeito: ["Comprei um produto e ele deu defeito. ", ["o que você comprou e quando", "qual é o defeito", "o que a loja respondeu"]],
  atraso: ["Fiz uma compra e a entrega não chegou no prazo. ", ["o prazo que prometeram", "há quantos dias está atrasado", "o que a loja ofereceu"]],
  cobranca: ["Recebi uma cobrança errada. ", ["o que foi cobrado e o valor", "se você já pagou", "o que a empresa respondeu"]],
  desistir: ["Quero desistir de uma compra. ", ["se foi na loja ou pela internet", "o dia da compra e o dia em que chegou", "se a loja aceitou devolver"]],
  anuncio: ["O que recebi não é o que o anúncio prometia. ", ["o que o anúncio dizia", "o que você recebeu", "se guardou foto ou print"]],
  outro: ["", ["o que aconteceu e quando", "quanto custou", "o que a empresa respondeu"]],
};

/** Regras inventadas, para mostrar a mesma ideia com outros documentos. */
const LUGARES = [
  ["Loja", "O cliente abriu a caixa. Ainda posso trocar?", "Pode, em até 30 dias, se vier com todos os acessórios.", "Política de troca", "item 4", ["Produto com a embalagem aberta ", "pode ser trocado em até 30 dias, desde que acompanhado de todos os acessórios", "."]],
  ["RH", "Com quanta antecedência eu peço férias?", "Com 45 dias, e o pedido vai para o seu gestor.", "Manual do funcionário", "item 12", ["O pedido de férias ", "deve ser enviado ao gestor com 45 dias de antecedência", ", pelo sistema interno."]],
  ["Condomínio", "Posso fazer obra no sábado?", "Pode, das 9h às 13h. Domingo e feriado, não.", "Regimento interno", "art. 22", ["Obras são permitidas de segunda a sexta, das 8h às 17h, ", "e aos sábados, das 9h às 13h, vedadas aos domingos e feriados", "."]],
  ["Assistência técnica", "O que significa o erro E4?", "A água não está saindo. Comece limpando o filtro.", "Manual da lavadora", "página 31", ["E4: ", "falha na saída de água. Limpe o filtro e verifique se a mangueira está dobrada", " antes de trocar a bomba."]],
  ["Escola", "Até quando posso trancar a matrícula?", "Até o 30º dia de aula, pela secretaria.", "Regulamento do aluno", "art. 9º", ["O trancamento ", "pode ser pedido na secretaria até o 30º dia letivo", " de cada semestre."]],
];

/** Cria um elemento. Texto entra sempre como texto, nunca como HTML. */
function el(nome, atributos = {}, ...filhos) {
  const no = document.createElement(nome);
  for (const [chave, valor] of Object.entries(atributos)) {
    if (chave.startsWith("on")) no.addEventListener(chave.slice(2), valor);
    else if (valor !== null) no.setAttribute(chave, valor);
  }
  no.append(...filhos.filter((f) => f !== null));
  return no;
}

function contar() {
  const n = relato.value.trim().length;
  $("contagem").hidden = n < MAXIMO - 500;
  $("contagem").classList.toggle("passou", n > MAXIMO);
  $("contagem").textContent = `${n.toLocaleString("pt-BR")} de ${MAXIMO.toLocaleString("pt-BR")} caracteres`;
}

function mostrarErro(mensagem) {
  $("erro").textContent = mensagem;
  $("erro").hidden = !mensagem;
}

async function pedir(corpo) {
  let resposta;
  try {
    resposta = await fetch("/api/caso", {
      method: "POST",
      headers: { "content-type": "application/json" },
      body: JSON.stringify(corpo),
    });
  } catch {
    throw new Error("Não consegui falar com o servidor. Confira a internet e tente de novo.");
  }
  // Se a função passar do tempo ou o firewall barrar, a Vercel responde uma página, e não JSON.
  const dados = await resposta.json().catch(() => ({}));
  if (!resposta.ok) {
    if (resposta.status === 429 && !dados.erro) {
      throw new Error("Você já analisou muitos casos. Tente de novo em 10 minutos.");
    }
    throw new Error(dados.erro ?? "A análise demorou demais e foi interrompida. Tente de novo.");
  }
  return dados;
}

function escolherTipo(tipo) {
  const [comeco, dicas] = TIPOS[tipo];
  $("lista-dicas").replaceChildren(...dicas.map((d) => el("li", {}, d)));
  // O que a pessoa escreveu nunca é apagado: só troca o começo pronto por outro.
  if (soComeco(relato.value)) relato.value = comeco;
}

function soComeco(texto) {
  return !texto.trim() || Object.values(TIPOS).some(([comeco]) => comeco.trim() === texto.trim());
}

/** Mostra em que pé está a análise: as etapas prontas, a de agora e as que faltam. */
function andamento(atual, ...etapas) {
  $("perguntas").hidden = true;
  $("espera").hidden = false;
  $("etapas").replaceChildren(
    ...etapas.map((e, i) => el("li", { class: i < atual ? "pronta" : i === atual ? "agora" : null }, e)),
  );
}

async function analisar(evento) {
  evento.preventDefault();
  const texto = relato.value.trim();
  if (soComeco(texto) || texto.length < 25) {
    mostrarErro(texto ? "Conte um pouco mais. Só com isso não dá para achar a resposta." : "Escreva o que aconteceu no quadro acima.");
    relato.focus();
    return;
  }
  mostrarErro("");
  const minha = ++vez;
  andamento(0, "Entendendo o caso e procurando na lei", "Lendo os artigos e escrevendo a resposta");
  $("titulo-espera").focus({ preventScroll: true });
  $("caso").scrollIntoView({ block: "nearest" });
  try {
    if (busca.relato !== texto) {
      const achados = await pedir({ relato: texto });
      if (minha !== vez) return;
      busca = { relato: texto, ...achados };
    }
    const { buscas, artigos, questoes } = busca;
    andamento(1, `Procurei ${assuntos(buscas)} na lei`, `Lendo ${artigos.length} artigos e escrevendo a resposta`);
    const resposta = await pedir({ relato: texto, artigos, questoes });
    if (minha === vez) mostrar({ relato: texto, buscas, resposta });
  } catch (erro) {
    if (minha !== vez) return;
    voltarAoFormulario();
    mostrarErro(erro.message);
    relato.focus();
  }
}

function assuntos(buscas) {
  return buscas.length === 1 ? "1 assunto" : `${buscas.length} assuntos`;
}

function voltarAoFormulario() {
  $("espera").hidden = true;
  $("perguntas").hidden = false;
}

function mostrar({ relato: texto, buscas, resposta, titulo }) {
  const gravado = Boolean(titulo);
  const cabeca = el("h2", { id: "titulo-resultado", tabindex: "-1" }, titulo ?? (resposta.recusa ? "A lei que eu li não cobre o caso" : "O que a lei diz sobre o seu caso"));
  resultado.replaceChildren(
    contexto(cabeca, texto, buscas, resposta, gravado),
    ...(resposta.recusa ? recusa(resposta) : analise(resposta, texto, gravado)),
  );
  // O botão Voltar do navegador traz o formulário de volta, em vez de sair do site.
  history.replaceState(null, "", "/");
  history.pushState({ resultado: true }, "");
  trocarTela(true);
  resultado.classList.add("chegou");
  cabeca.focus({ preventScroll: true });
  const citacao = resultado.querySelector("blockquote");
  if (citacao.scrollHeight <= citacao.clientHeight + 2) $("ver-relato").hidden = true;
}

function trocarTela(comResultado) {
  vez += 1;
  voltarAoFormulario();
  $("entrada").hidden = comResultado;
  resultado.hidden = !comResultado;
  scrollTo({ top: 0, behavior: "instant" });
}

function contexto(cabeca, texto, buscas, resposta, gravado) {
  const citacao = el("blockquote", { class: "curto" }, texto);
  const ver = el("button", { id: "ver-relato", type: "button", class: "discreto", "aria-expanded": "false" }, "Ler o caso inteiro");
  ver.addEventListener("click", () => {
    const curto = citacao.classList.toggle("curto");
    ver.textContent = curto ? "Ler o caso inteiro" : "Mostrar só o começo";
    ver.setAttribute("aria-expanded", String(!curto));
  });
  const temas = resposta.afirmacoes ?? [];
  return el("div", { class: "relatado" }, el("div", { class: "largura" },
    el("button", { type: "button", class: "voltar", onclick: () => entrada(!gravado) }, gravado ? "Voltar e contar o meu caso" : "Voltar e mudar o texto"),
    cabeca,
    el("div", { class: "resumo" },
      el("div", { class: "contado" },
        el("h3", {}, gravado ? "O caso" : "O que você contou"),
        citacao,
        ver),
      temas.length
        ? el("div", { class: "indice" },
            el("h3", {}, temas.length === 1 ? "Achei 1 resposta" : `Achei ${temas.length} respostas`),
            el("ol", {}, ...temas.map((a, i) => el("li", {}, el("a", { href: `#resposta-${i + 1}` }, a.tema)))))
        : null),
    buscas.length
      ? el("details", { class: "origem" },
          el("summary", {}, `Ver o que eu procurei na lei (${assuntos(buscas)})`),
          el("ul", {}, ...buscas.map((b) => el("li", {}, b))))
      : null,
    gravado ? el("p", { class: "origem" }, "Esta resposta foi gerada antes e está gravada, sem retoque.") : null,
  ));
}

function entrada(manterTexto) {
  if (!manterTexto && !resultado.hidden) limpar();
  contar();
  mostrarErro("");
  history.pushState(null, "", "/");
  trocarTela(false);
  relato.focus({ preventScroll: true });
}

function limpar() {
  relato.value = "";
  formulario.querySelectorAll("[name=tipo]").forEach((r) => { r.checked = false; });
  escolherTipo("outro");
}

function recusa({ recusa: motivo, lidos }) {
  return [
    el("div", { class: "largura sem-resposta" },
      el("p", { class: "recusa" }, motivo),
      lidos.length ? el("p", {}, `Li estes artigos e nenhum responde: ${lidos.join("; ")}.`) : null,
      el("button", { type: "button", class: "principal", onclick: () => entrada(true) }, "Contar de outro jeito")),
  ];
}

function analise(resposta, texto, gravado) {
  const varias = resposta.afirmacoes.length > 1;
  const listas = [
    ["O que ainda falta saber", resposta.perguntas_ao_cliente],
    ["O que estes artigos não respondem", resposta.sem_resposta],
  ].filter(([, itens]) => itens.length);
  return [
    el("div", { class: "largura" },
      el("p", { class: "legenda" }, "O que está ", el("mark", {}, "pintado de amarelo"), " é a parte da lei que serve de prova."),
      ...resposta.afirmacoes.map((a, i) =>
      el("article", { class: "afirmacao", id: `resposta-${i + 1}` },
        el("div", { class: "explicacao" },
          el("h3", {}, varias ? el("span", { class: "passo" }, String(i + 1)) : null, a.tema),
          el("p", {}, a.texto)),
        el("div", { class: "folhas" }, ...a.artigos.map(folha)),
      ),
    )),
    el("div", { class: "depois" }, el("div", { class: "largura" },
      listas.length
        ? el("div", { class: "faltas" },
            ...listas.map(([titulo, itens]) => el("div", {}, el("h3", {}, titulo), el("ul", {}, ...itens.map((i) => el("li", {}, i))))))
        : null,
      el("h3", { class: "agora-que" }, "E agora, o que fazer?"),
      el("ol", { class: "proximos" },
        el("li", {}, el("b", {}, "Junte as provas."), " Nota fiscal, conversas, fotos e números de protocolo."),
        el("li", {}, el("b", {}, "Fale com a empresa."), " Mostre o artigo da lei que apareceu aqui."),
        el("li", {}, el("b", {}, "Não resolveu?"), " Reclame no ", el("a", { href: "https://www.consumidor.gov.br", target: "_blank", rel: "noopener" }, "consumidor.gov.br"), " ou procure o Procon da sua cidade.")),
      acoes(emTexto(resposta, texto), gravado),
      el("p", { class: "limite" }, resposta.limite))),
  ];
}

function folha(artigo) {
  const visiveis = trechosVisiveis(artigo.paragrafos);
  const corpo = el("div", { class: "lei" });
  const desenhar = (inteiro) => {
    const linhas = [];
    let pulou = false;
    artigo.paragrafos.forEach((p, i) => {
      if (inteiro || visiveis.has(i)) {
        if (pulou) linhas.push(el("p", { class: "pulo" }, "[…]"));
        linhas.push(paragrafo(p, i === 0 ? artigo.artigo : null));
        pulou = false;
      } else pulou = true;
    });
    if (pulou) linhas.push(el("p", { class: "pulo" }, "[…]"));
    corpo.replaceChildren(...linhas);
  };
  desenhar(false);

  let botao = null;
  if (visiveis.size < artigo.paragrafos.length) {
    botao = el("button", { type: "button", class: "discreto", "aria-expanded": "false" }, "Ver o artigo inteiro");
    botao.addEventListener("click", () => {
      const abrir = botao.getAttribute("aria-expanded") === "false";
      resultado.classList.remove("chegou"); // a marca só é riscada na chegada
      desenhar(abrir);
      botao.setAttribute("aria-expanded", String(abrir));
      botao.textContent = abrir ? "Ver só o trecho citado" : "Ver o artigo inteiro";
    });
  }
  return el("figure", { class: "folha" },
    el("figcaption", { class: "cabeco" }, el("span", {}, `${artigo.documento} (${artigo.norma})`), artigo.pagina ? el("span", {}, String(artigo.pagina)) : null),
    corpo,
    artigo.aviso ? el("p", { class: "aviso" }, artigo.aviso) : null,
    el("div", { class: "pe" }, botao, el("a", { href: artigo.fonte, target: "_blank", rel: "noopener" }, "Abrir no site da Câmara")),
    el("span", { class: "etiqueta" }, etiqueta(artigo)),
  );
}

/** "art. 14, caput e § 3º" */
function etiqueta({ artigo, dispositivos }) {
  const partes = dispositivos.map((d) => d.slice(artigo.length + 2)).filter(Boolean);
  if (!partes.length) return artigo;
  return `${artigo}, ${new Intl.ListFormat("pt-BR").format(partes)}`;
}

/** O trecho marcado, o parágrafo de que ele faz parte e o caput. */
function trechosVisiveis(paragrafos) {
  const visiveis = new Set([0]);
  paragrafos.forEach((p, i) => {
    if (!p.marcas.length) return;
    visiveis.add(i);
    while (i > 0 && !/^(§|Parágrafo único)/.test(paragrafos[i].texto)) i -= 1;
    visiveis.add(i);
  });
  return visiveis;
}

function paragrafo({ texto, marcas }, nome) {
  const p = el("p", {});
  if (nome) p.append(el("b", {}, `${nome[0].toUpperCase()}${nome.slice(1)}${nome.endsWith("º") ? "" : "."}`), " ");
  // O Python conta caracteres e o JavaScript conta pares, então a conta é feita sobre a lista.
  const letras = [...texto];
  let fim = 0;
  for (const [inicio, proximo] of marcas) {
    p.append(letras.slice(fim, inicio).join(""), el("mark", {}, letras.slice(inicio, proximo).join("")));
    fim = proximo;
  }
  p.append(letras.slice(fim).join(""));
  return p;
}

function emTexto(resposta, texto) {
  const linhas = ["CASO", texto, ""];
  resposta.afirmacoes.forEach((a, i) => {
    linhas.push(`${i + 1}. ${a.tema}`, a.texto);
    for (const artigo of a.artigos) {
      const trechos = artigo.paragrafos.flatMap((p) => p.marcas.map(([de, ate]) => [...p.texto].slice(de, ate).join("")));
      linhas.push(`${artigo.norma}, ${artigo.dispositivos.join("; ")}: “${trechos.join(" […] ")}”`);
      if (artigo.aviso) linhas.push(`Atenção: ${artigo.aviso}`);
    }
    linhas.push("");
  });
  for (const [titulo, itens] of [["O QUE AINDA FALTA SABER", resposta.perguntas_ao_cliente], ["O QUE ESTES ARTIGOS NÃO RESPONDEM", resposta.sem_resposta]]) {
    if (itens.length) linhas.push(titulo, ...itens.map((i) => `- ${i}`), "");
  }
  return [...linhas, resposta.limite].join("\n");
}

function acoes(texto, gravado) {
  const aviso = el("p", { class: "copiado", role: "status" });
  const copiar = el("button", { type: "button", class: gravado ? "secundario" : "principal" }, "Copiar a resposta");
  copiar.addEventListener("click", async () => {
    try {
      await navigator.clipboard.writeText(texto);
      aviso.textContent = "Resposta copiada, com os artigos.";
    } catch {
      aviso.textContent = "O navegador não deixou copiar. Selecione o texto da página.";
    }
  });
  const outro = el("button", { type: "button", class: gravado ? "principal" : "secundario", onclick: () => entrada(false) }, gravado ? "Contar o meu caso" : "Contar outro caso");
  return el("div", { class: "acoes" }, ...(gravado ? [outro, copiar] : [copiar, outro]), aviso);
}

async function carregarExemplos() {
  const resposta = await fetch("/exemplos.json");
  const exemplos = await resposta.json();
  $("exemplos").replaceChildren(
    ...exemplos.map((e) => el("li", {}, el("button", { type: "button", onclick: () => mostrar(e) }, e.titulo))),
  );
}

function mostrarLugar(indice) {
  const [, pergunta, resposta, documento, onde, [antes, marcado, resto]] = LUGARES[indice];
  $("lugares").querySelectorAll("button").forEach((b, i) => b.setAttribute("aria-pressed", String(i === indice)));
  $("demonstracao").replaceChildren(
    el("div", { class: "conversa" }, el("p", { class: "fala" }, pergunta), el("p", { class: "devolve" }, resposta)),
    el("figure", { class: "folha" },
      el("figcaption", { class: "cabeco" }, el("span", {}, documento)),
      el("div", { class: "lei" }, el("p", {}, antes, el("mark", {}, marcado), resto)),
      el("span", { class: "etiqueta" }, onde)),
  );
}

formulario.addEventListener("submit", analisar);
relato.addEventListener("input", () => {
  contar();
  mostrarErro("");
});
formulario.querySelectorAll("[name=tipo]").forEach((r) => {
  r.addEventListener("change", () => {
    escolherTipo(r.value);
    mostrarErro("");
  });
  // O navegador guarda a escolha ao recarregar a página.
  if (r.checked) escolherTipo(r.value);
});
if (!formulario.querySelector("[name=tipo]:checked")) escolherTipo("outro");
addEventListener("popstate", () => {
  if (location.hash) return; // só andou dentro da página
  const comResultado = Boolean(history.state?.resultado) && resultado.childElementCount > 0;
  if (comResultado === resultado.hidden) trocarTela(comResultado);
});
$("lugares").replaceChildren(...LUGARES.map(([nome], i) => el("button", { type: "button", onclick: () => mostrarLugar(i) }, nome)));
mostrarLugar(0);
contar();
carregarExemplos().catch(() => { document.querySelector(".exemplos").hidden = true; });
