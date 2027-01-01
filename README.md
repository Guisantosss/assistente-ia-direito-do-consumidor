# Consumidor com fonte

**Você conta o problema em português comum. Ele responde e mostra, marcado, o trecho da lei em que se baseou.**

Projeto criado por **[Guilherme Santos](https://github.com/Guisantosss)**.

### [Abrir o site e testar](https://consumidor-com-fonte.vercel.app)

[![Página inicial: a pergunta "Teve problema com uma compra?", seis tipos de problema para escolher e um quadro para contar o que aconteceu.](docs/tela.png)](https://consumidor-com-fonte.vercel.app)

## As dores que ele resolve

Quase toda empresa tem um documento que ninguém tem tempo de ler: a política de troca, o regimento, o manual, o contrato. A resposta está lá, mas quem precisa dela não acha.

| A dor | O que muda com o assistente |
| --- | --- |
| Achar a regra certa demora, e o texto é difícil | A pessoa pergunta do jeito dela e recebe a resposta em português simples, em até 1 minuto |
| Cada um responde de um jeito | Todos consultam o mesmo documento |
| As mesmas dúvidas param sempre no mesmo colega | Esse colega só precisa entrar nos casos difíceis |
| A IA comum pode inventar, e não dá para perceber | O trecho do documento aparece marcado ao lado, para conferir |
| Mesmo sem saber, a IA comum costuma responder | Ele avisa quando não acha a resposta nos documentos |

## Como funciona

Ele só responde com base nos documentos que recebeu, e sempre mostra de onde tirou.

1. **A pessoa conta o que aconteceu**, do jeito dela, sem precisar saber o termo certo.
2. **Ele procura nos documentos** e responde em português simples.
3. **Um programa confere** se o trecho citado está mesmo no documento, palavra por palavra. Se não estiver, a resposta não aparece.
4. **Se os documentos não respondem, ele avisa.**

![Uma resposta pronta: à esquerda, a explicação sobre uma queda no supermercado. À direita, o artigo 14 do Código de Defesa do Consumidor com o trecho citado pintado de amarelo.](docs/resposta.png)

O exemplo daqui é o direito do consumidor, porque a lei é pública e quase todo mundo já teve problema com uma compra.

## Onde mais resolve

O consumidor foi o primeiro caso. A mesma dor aparece em todo lugar que tem regra escrita. Trocando a lei pelos documentos do lugar, a ideia serve para:

| Onde | A dor | O que daria para perguntar |
| --- | --- | --- |
| **Condomínio** | Ninguém acha a regra no regimento, e tudo vai parar no síndico | "Posso fazer obra no sábado?" |
| **Empresa grande** | Muita gente trabalha lá e não conhece as diretrizes | "Preciso de aprovação para esta compra?" |
| **Funcionário novo** | Não sabe como as coisas são feitas ali, e a internet também não | "Qual é o passo a passo para pedir reembolso?" |
| **Loja** | Cada vendedor explica a troca de um jeito | "O cliente abriu a caixa. Ainda posso trocar?" |
| **RH** | As mesmas dúvidas chegam toda semana | "Quantos dias de licença eu tenho?" |
| **Assistência técnica** | O técnico interrompe o serviço para abrir o manual | "O que significa o erro E4?" |
| **Imobiliária** | O contrato é longo e o inquilino quer saber agora | "Qual é a multa se eu sair antes?" |
| **Escola** | A secretaria repete a mesma resposta o dia todo | "Até quando posso trancar a matrícula?" |

Estes são exemplos do que daria para fazer. O que está pronto e no ar é o de direito do consumidor. Com documentos internos, ainda seria preciso ter login e uma IA contratada que não use os dados da empresa.

O passo a passo está em **[como adaptar para uma empresa](docs/adaptar-para-empresa.md)**.

## Dá para confiar?

Ele ajuda a achar a resposta mais rápido, mas ainda erra, e os erros estão publicados aqui.

O teste usa 20 casos, com 30 questões dentro deles. Ele respondeu **25 com o artigo certo**. A versão anterior, nos mesmos casos, acertou 21. Três dos casos nem eram de consumidor, como um aluguel entre pessoas, e ele recusou os três. O erro mais comum é deixar uma das questões sem resposta. Por isso o artigo aparece sempre ao lado, para a pessoa conferir.

O conteúdo é informativo e não substitui um advogado.

## Para quem é da área

É um projeto de RAG em Python, sem framework: embeddings do Gemini, busca vetorial com NumPy, saída estruturada e conferência das citações em código. O site roda na Vercel.

- **A busca foi escolhida medindo.** Com 45 perguntas, os embeddings acharam o artigo certo entre os 5 primeiros em 98% delas, contra 67% da busca por palavras.
- **Os acertos esperados foram registrados antes do teste.** Os ajustes foram feitos com outros 20 casos, e a única correção que veio do teste está contada nos detalhes técnicos.
- **O modelo não escolhe a citação sozinho.** O código localiza o trecho e escreve o artigo, o parágrafo e a página.

As decisões, as medidas completas, os limites e como rodar estão em **[detalhes técnicos](docs/detalhes-tecnicos.md)**.

## Quem fez

A ideia e o projeto são de [Guilherme Santos](https://github.com/Guisantosss), que está estudando engenharia de IA. O código foi escrito com a ajuda do Claude, uma IA de programação.

© 2026 Guilherme Santos. Todos os direitos reservados. O código está público para consulta, e copiar, vender ou usar em outro produto depende de [autorização do autor](LICENSE). As fontes em `public/fontes` têm licença própria (SIL OFL 1.1).
