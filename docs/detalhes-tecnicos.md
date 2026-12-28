# Detalhes técnicos

Esta página é para quem é da área: como cada parte foi feita, o que foi medido e onde ainda erra. A apresentação do projeto está no [README](../README.md).

- [Leitura dos PDFs](#leitura-dos-pdfs)
- [Avaliação da busca](#avaliação-da-busca)
- [Resposta com citação conferida](#resposta-com-citação-conferida)
- [Avaliação das respostas](#avaliação-das-respostas)
- [Página web](#página-web)
- [Rodando](#rodando)
- [Próximos passos](#próximos-passos)

## Leitura dos PDFs

O artigo é a unidade de citação, então a base é organizada por artigo, e cada parágrafo guarda a página do PDF em que está.

- **Só abre o próximo artigo da sequência.** Uma linha que começa com "Art. 18" no meio do artigo 7 é uma referência, e não um artigo novo.
- **Cada documento tem um gabarito.** O arquivo `data/documentos.toml` diz quais artigos devem existir. Se faltar ou sobrar algum, o preparo para com erro.
- **Texto quebrado é recusado.** Alguns PDFs guardam "uti l iza" no lugar de "utiliza", o que estragaria a busca sem dar nenhum aviso.

## Documentos

| Documento | Artigos |
| --- | --- |
| Código de Defesa do Consumidor (Lei 8.078/1990) | 131 |
| Decreto 7.962/2013, comércio eletrônico | 9 |
| Decreto 13.135/2026, atendimento ao consumidor (SAC) | 25 |

Os textos vêm do portal da Câmara dos Deputados, e os endereços estão em `data/documentos.toml`. O CDC é o PDF oficial, gerado em 16/11/2026. Os decretos só existem lá como página, então `ferramentas/pagina_para_pdf.py` gerou os PDFs a partir dela.

O art. 57 do CDC está com a redação da Medida Provisória 1.393/2026. O Congresso aprovou uma versão dela (PLV 17/2026) que, em 26/12/2026, aguardava sanção, com prazo até 11/01/2027. Depois disso, o CDC precisa ser baixado de novo.

## Avaliação da busca

São 60 perguntas em `avaliacao/perguntas.toml`: 45 que os documentos respondem, cada uma com o artigo esperado, e 15 que eles não respondem. Elas foram registradas no repositório antes de a busca existir.

Resultado com as 45 que têm resposta:

| Busca | Certo em 1º | Entre os 3 primeiros | Entre os 5 primeiros |
| --- | --- | --- | --- |
| BM25, artigo inteiro | 19 (42%) | 27 (60%) | 30 (67%) |
| BM25, por parágrafo | 21 (47%) | 27 (60%) | 30 (67%) |
| **Embeddings** | **44 (98%)** | **44 (98%)** | **44 (98%)** |
| BM25 e embeddings | 29 (64%) | 35 (78%) | 39 (87%) |

A meta era 90% entre os 5 primeiros. O assistente usa só os embeddings.

- **O BM25 erra pelo vocabulário.** Ele só acha palavras iguais, e quem reclama não fala como a lei: a pergunta diz "pedir o dinheiro de volta" e o artigo diz "restituição da quantia paga". Os embeddings comparam o sentido.
- **Combinar as duas piorou.** A fusão por posição dá o mesmo peso às duas buscas, e aqui uma é muito mais fraca. Não ajustei os pesos, porque com 45 perguntas isso seria ajustar a busca à prova.
- **O erro que sobrou** é o da geladeira há mais de 30 dias na assistência. O art. 18 fala em "vício" não "sanado" e ficou logo atrás de outros com nota quase igual.

### Segundo conjunto

Depois de escolhida a busca, juntei mais 15 perguntas, escritas pelo ChatGPT, em `avaliacao/perguntas-extras.toml`. Os artigos esperados foram definidos lendo a lei e registrados antes da medição. 14 têm resposta nos documentos:

| Busca | Certo em 1º | Entre os 3 primeiros | Entre os 5 primeiros |
| --- | --- | --- | --- |
| BM25, artigo inteiro | 2 (14%) | 5 (36%) | 8 (57%) |
| BM25, por parágrafo | 4 (29%) | 6 (43%) | 7 (50%) |
| **Embeddings** | **13 (93%)** | **14 (100%)** | **14 (100%)** |
| BM25 e embeddings | 7 (50%) | 10 (71%) | 11 (79%) |

A pergunta 5, sobre trocar um produto por não ter gostado, começou como "sem resposta". Depois da medição, decidi que o assistente deve explicar os arts. 18 e 49 nesse caso, e a tabela já conta assim.

A ordem entre as buscas se manteve em perguntas que não influenciaram a escolha.

### Limites desta medida

- As perguntas dos dois conjuntos são claras e bem escritas. Um consumidor irritado escreve com gíria, erro e história no meio, e o número deve ser menor. Foi o que aconteceu com os casos, mais abaixo.
- São 59 perguntas com resposta. Diferenças de uma ou duas não provam nada.
- A nota da busca não diz quando falta resposta. A melhor nota das perguntas sem resposta chega a 0,70, e a de algumas com resposta começa em 0,67. Quem recusa precisa ser a etapa de resposta.

### Como os embeddings são feitos

O modelo é o `gemini-embedding-2`, com 768 dimensões. Cada parágrafo ou inciso vira um vetor junto com o caput, e o artigo fica com a nota do seu melhor trecho. São 601 vetores, comparados em memória com NumPy, sem banco vetorial. Eles ficam gravados no repositório, então os testes e a avaliação rodam sem chave e sem gastar cota.

### Casos: uma busca para cada questão

Quem atende um cliente não recebe uma pergunta, recebe uma história com várias questões dentro. Um único vetor para o relato inteiro mistura todas. Por isso o `gemini-3.5-flash-lite` lê o relato e escreve de uma a quatro buscas com o vocabulário da lei. Os resultados se revezam com os do relato original até somar 8 artigos.

Comparei dez jeitos de buscar com as 59 perguntas que têm resposta. Estes são os principais:

| Busca, com embeddings | Certo em 1º | Entre os 3 primeiros | Entre os 5 primeiros | Entre os 8 primeiros |
| --- | --- | --- | --- | --- |
| Só o relato | 57 | 58 | 58 | 59 |
| Só um artigo hipotético (HyDE) | 49 | 56 | 57 | 58 |
| Só as buscas escritas pelo modelo | 40 | 51 | 55 | 58 |
| Relato e buscas, fusão por posição | 48 | 56 | 57 | 59 |
| **Relato e buscas se revezando** | **57** | **59** | **59** | **59** |

As diferenças no topo da tabela são pequenas demais para provar alguma coisa. O motivo da escolha é que o revezamento guarda lugar para cada questão, e isso só aparece em relatos longos. Para medir, usei 20 casos escritos pelo ChatGPT, em `avaliacao/casos.toml`, com 33 questões e os artigos esperados de cada uma, registrados antes da medição:

| Busca | Questões com o artigo certo entre os 8 |
| --- | --- |
| BM25, artigo inteiro | 10 de 33 (30%) |
| BM25 e embeddings | 19 de 33 (58%) |
| Embeddings, só o relato | 26 de 33 (79%) |
| **Embeddings, relato e buscas se revezando** | **30 de 33 (91%)** |

## Resposta com citação conferida

```console
$ python -m consumidor.responder "Escorreguei em um líquido derramado no corredor do supermercado e machuquei o braço..."

1. Responsabilidade civil por acidente
   O cliente pode exigir a reparação dos danos causados pela queda, pois o fornecedor responde
   independentemente de culpa por defeitos relativos à segurança. O estabelecimento só não será
   responsabilizado se provar que o defeito não existe ou que houve culpa exclusiva do consumidor
   ou de terceiro.
   > Lei 8.078/1990, art. 14, caput (p. 5): “O fornecedor de serviços responde, independentemente
     da existência de culpa, pela reparação dos danos causados aos consumidores [...]”
   > Lei 8.078/1990, art. 14, § 3º (p. 5): “O fornecedor de serviços só não será responsabilizado
     quando provar: [...]”
[...]
Perguntar ao cliente
- Existe atestado ou laudo médico que comprove o afastamento do trabalho por cinco dias?

Sem resposta nestes documentos
- A lei não define os valores específicos de indenização por danos materiais e morais aplicáveis
  ao caso.
```

Este é o caso 8, com cortes marcados por `[...]`. A resposta inteira está em `avaliacao/respostas.json`.

1. A busca por questões escolhe 8 artigos.
2. O `gemini-3.5-flash-lite` responde só com eles e copia, para cada afirmação, o trecho da lei que a sustenta. Ele também lista o que falta perguntar ao cliente e o que os documentos não resolvem.
3. **O código confere** se o artigo estava entre os enviados e se o trecho está mesmo nele, palavra por palavra. Se não estiver, o modelo recebe o erro e tenta mais uma vez. Se errar de novo, o assistente recusa.
4. **O código localiza** o trecho e escreve o dispositivo e a página. O modelo não escolhe o número do parágrafo, então não tem como errar esse número.

Resposta que cita súmula ou tribunal também é recusada, porque nenhum dos dois está nos documentos.

A conferência garante que o trecho existe na lei. Ela não garante que a explicação em volta dele está certa, e por isso a fidelidade é medida à parte.

### Avaliação das respostas

| Medida | 75 perguntas já vistas | 20 casos novos | Meta |
| --- | --- | --- | --- |
| Cita um dos artigos esperados | 59 de 59 (100%) | 24 de 33 questões (73%) | 85% |
| Recusa quando os documentos não respondem | 16 de 16 (100%) | não se aplica | 90% |
| Fiel à lei, segundo outro modelo | 55 de 59 (93%) | 16 de 19 (84%) | 90% |

**O número que vale é o dos casos.** As 75 perguntas ajudaram a corrigir a instrução, então 100% nelas não prova nada além de que nada quebrou. Os 20 casos foram respondidos uma única vez, depois de a instrução estar fechada, e nada foi ajustado com base neles. Eles ficaram abaixo da meta nas duas medidas.

As 9 questões perdidas:

- **3 na busca.** O prazo para reclamar (caso 1), o serviço que o consumidor não pediu (caso 5) e a correção do cadastro de inadimplentes (caso 16) não chegaram ao modelo.
- **5 na resposta.** O artigo chegou, mas a questão ficou sem tratamento ou foi respondida por outro artigo (casos 2, 3, 7, 9 e 14). A multa de fidelidade foi perdida duas vezes.
- **1 recusa errada.** O cinema que proíbe comida de fora (caso 15) tinha o art. 39 na mão, e o modelo recusou.

Citar o artigo esperado também não é acertar tudo. No caso 6, do carro usado, a resposta conta o prazo de 90 dias a partir da entrega e não avisa que, em defeito oculto, ele começa quando o defeito aparece (art. 26, § 3º). O juiz deixou esse erro passar.

**As infidelidades são quase todas exceções esquecidas.** No caso 3, por exemplo, a resposta promete a devolução em dobro sem dizer que ela não vale para engano justificável.

**Raciocinar antes de responder** (`thinkingLevel` em `medium`) foi o que deu estabilidade. Sem isso, o mesmo modelo recusava ou respondia a mesma pergunta conforme a vez.

### Limites destas medidas

- Os casos e as perguntas extras foram escritos pelo ChatGPT, e os artigos esperados foram definidos pelo Claude lendo a lei. Nenhum advogado revisou.
- A base não tem jurisprudência, Código Civil nem leis especiais. Quatro dos casos dependem delas em parte, e isso está anotado no campo `falta`.
- Quem julga a fidelidade é o `gemini-3.6-flash`, outro modelo da mesma família, que também erra.

As respostas estão em `avaliacao/respostas.json`, e `python -m consumidor.avaliar_respostas` mostra as medidas sem gastar cota. Com `--gerar`, ele refaz o que mudou. Com `--julgar`, pede ao `gemini-3.6-flash` os julgamentos que faltam.

## Página web

A pessoa escreve o caso e vê cada resposta ao lado da folha da lei, com o trecho citado marcado. São arquivos estáticos em `public/`, sem framework, e uma função Python em `api/caso.py`.

- **Cada caso são dois pedidos.** O primeiro busca os artigos e o segundo responde com eles. Assim a página mostra o que está sendo procurado enquanto a resposta não chega.
- **O servidor calcula a marca.** Ele devolve o artigo inteiro e a posição exata do trecho, então o que aparece marcado é o que foi conferido.
- **O tipo de problema só ajuda a escrever.** Ele põe um começo no quadro e mostra o que vale contar. O modelo recebe apenas o texto.
- **Os exemplos são respostas gravadas da avaliação.** Eles abrem na hora e funcionam mesmo sem cota.
- **Limite por visitante:** 5 casos a cada 10 minutos e 20 por dia. A contagem fica na memória do servidor, e a Vercel pode ligar mais de um. Por isso o firewall dela tem uma segunda regra, um pouco mais folgada: 15 pedidos a cada 10 minutos por IP em `/api/caso`. Se tudo falhar, a cota gratuita do Gemini acaba e nada é cobrado.
- **Dados pessoais:** o Gemini gratuito pode guardar, ler e usar o que recebe. A página avisa, e o servidor recusa texto com CPF, e-mail ou telefone antes de enviar. Nome e endereço ele não reconhece.
- **Europa:** os [termos do Gemini](https://ai.google.dev/gemini-api/terms) não permitem oferecer a versão gratuita no Espaço Econômico Europeu, no Reino Unido e na Suíça. Lá só os exemplos funcionam.

Para abrir no computador, com a variável `GEMINI_API_KEY` definida:

```bash
python ferramentas/pagina_local.py    # http://localhost:8000
```

## Rodando

Precisa de Python 3.11 ou mais novo.

```bash
python -m venv .venv
source .venv/bin/activate        # no Windows: .venv\Scripts\activate
pip install -r requirements-dev.txt
pytest
python -m consumidor.preparar    # lê data/pdfs e grava data/artigos.json
python -m consumidor.avaliar     # mede as buscas e lista os erros
```

Se a base ou as perguntas mudarem, `python -m consumidor.vetorizar` refaz os vetores. Se as respostas mudarem, `python -m consumidor.exemplos` refaz os exemplos da página. O `vetorizar`, o `responder` e `avaliar_respostas` com `--gerar` ou `--julgar` precisam da variável `GEMINI_API_KEY`.

## Próximos passos

- [x] Incluir os PDFs e gerar a base
- [x] Escrever as perguntas de avaliação e medir a busca com BM25
- [x] Comparar BM25, embeddings e a combinação dos dois
- [x] Gerar respostas com citação conferida
- [x] Separar o caso em questões e citar o dispositivo exato
- [x] Medir a fidelidade
- [ ] Recuperar as questões que os casos mostraram, e medir com casos novos
- [x] Página web
- [x] Publicar
