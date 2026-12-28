const MAXIMO = 3000;
const $ = (id) => document.getElementById(id);
const formulario = $("caso");
const relato = $("relato");
const resultado = $("resultado");
/** A última busca, para uma nova tentativa não gastar outra. */
let busca = { relato: null };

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

async function analisar(evento) {
  evento.preventDefault();
  const texto = relato.value.trim();
  mostrarErro("");
  $("analisar").disabled = relato.readOnly = true;
  $("andamento").textContent = "Separando as questões do caso…";
  try {
    if (busca.relato !== texto) busca = { relato: texto, ...(await pedir({ relato: texto })) };
    const { buscas, artigos } = busca;
    $("andamento").textContent = `Lendo ${artigos.length} artigos sobre ${buscas.join(", ")}…`;
    mostrar({ relato: texto, buscas, resposta: await pedir({ relato: texto, artigos }) });
  } catch (erro) {
    mostrarErro(erro.message);
    relato.focus();
  } finally {
    $("analisar").disabled = relato.readOnly = false;
    $("andamento").textContent = "";
  }
}

function mostrar({ relato: texto, buscas, resposta, titulo }) {
  const cabeca = el("h2", { id: "titulo-resultado", tabindex: "-1" }, titulo ?? (resposta.recusa ? "A lei que eu li não cobre o caso" : "O que a lei diz sobre o caso"));
  resultado.replaceChildren(
    contexto(cabeca, texto, buscas, Boolean(titulo)),
    ...(resposta.recusa ? recusa(resposta) : analise(resposta, texto)),
  );
  $("entrada").hidden = true;
  resultado.hidden = false;
  resultado.classList.add("chegou");
  scrollTo({ top: 0, behavior: "instant" });
  cabeca.focus({ preventScroll: true });
  const citacao = resultado.querySelector("blockquote");
  if (citacao.scrollHeight <= citacao.clientHeight + 2) $("ver-relato").hidden = true;
}

function contexto(cabeca, texto, buscas, gravado) {
  const citacao = el("blockquote", { class: "curto" }, texto);
  const ver = el("button", { id: "ver-relato", type: "button", class: "discreto", "aria-expanded": "false" }, "Ler o caso inteiro");
  ver.addEventListener("click", () => {
    const curto = citacao.classList.toggle("curto");
    ver.textContent = curto ? "Ler o caso inteiro" : "Mostrar só o começo";
    ver.setAttribute("aria-expanded", String(!curto));
  });
  const voltar = el("button", { type: "button", class: "discreto", onclick: () => entrada(!gravado) }, gravado ? "Analisar outro caso" : "Mudar o caso");
  return el("div", { class: "relatado" },
    cabeca,
    citacao,
    el("div", { class: "botoes" }, ver, voltar),
    buscas.length ? el("p", { class: "origem" }, `Buscas feitas na lei: ${buscas.join(", ")}.${gravado ? " Esta resposta foi gerada antes e está gravada, sem retoque." : ""}`) : null,
  );
}

function entrada(manterTexto) {
  if (!manterTexto) relato.value = "";
  contar();
  mostrarErro("");
  resultado.hidden = true;
  $("entrada").hidden = false;
  scrollTo({ top: 0, behavior: "instant" });
  relato.focus({ preventScroll: true });
}

function recusa({ recusa: motivo, lidos }) {
  return [
    el("p", { class: "recusa" }, motivo),
    lidos.length ? el("p", {}, `Li estes artigos e nenhum responde: ${lidos.join("; ")}.`) : null,
    el("button", { type: "button", class: "principal", onclick: () => entrada(true) }, "Contar de outro jeito"),
  ].filter(Boolean);
}

function analise(resposta, texto) {
  const listas = [
    ["Perguntar ao cliente", resposta.perguntas_ao_cliente],
    ["O que estes artigos não respondem", resposta.sem_resposta],
  ].filter(([, itens]) => itens.length);
  return [
    ...resposta.afirmacoes.map((a) =>
      el("article", { class: "afirmacao dupla" },
        el("div", {}, el("h3", {}, a.tema), el("p", { class: "texto" }, a.texto)),
        el("div", { class: "folhas" }, ...a.artigos.map(folha)),
      ),
    ),
    listas.length
      ? el("div", { class: "fecho dupla" },
          ...listas.map(([titulo, itens]) => el("div", {}, el("h3", {}, titulo), el("ul", {}, ...itens.map((i) => el("li", {}, i))))))
      : null,
    el("div", { class: "fecho" },
      el("p", { class: "limite" }, resposta.limite),
      copiar(emTexto(resposta, texto))),
  ].filter(Boolean);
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
  for (const [titulo, itens] of [["PERGUNTAR AO CLIENTE", resposta.perguntas_ao_cliente], ["O QUE ESTES ARTIGOS NÃO RESPONDEM", resposta.sem_resposta]]) {
    if (itens.length) linhas.push(titulo, ...itens.map((i) => `- ${i}`), "");
  }
  return [...linhas, resposta.limite].join("\n");
}

function copiar(texto) {
  const aviso = el("p", { class: "andamento", role: "status" });
  const botao = el("button", { type: "button", class: "principal" }, "Copiar a análise");
  botao.addEventListener("click", async () => {
    try {
      await navigator.clipboard.writeText(texto);
      aviso.textContent = "Análise copiada, com os artigos.";
    } catch {
      aviso.textContent = "O navegador não deixou copiar. Selecione o texto da página.";
    }
  });
  return el("div", { class: "acao" }, botao, aviso);
}

async function carregarExemplos() {
  const resposta = await fetch("/exemplos.json");
  const exemplos = await resposta.json();
  $("exemplos").replaceChildren(
    ...exemplos.map((e) => el("li", {}, el("button", { type: "button", class: "discreto", onclick: () => mostrar(e) }, e.titulo))),
  );
}

formulario.addEventListener("submit", analisar);
relato.addEventListener("input", contar);
contar();
carregarExemplos().catch(() => { document.querySelector(".exemplos").hidden = true; });
