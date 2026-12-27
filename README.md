# Consumidor com fonte

Assistente que responde dúvidas de direito do consumidor e mostra o artigo da lei que sustenta cada resposta. **Em construção:** a base de artigos e a busca estão prontas e medidas. A resposta escrita ainda não existe.

O conteúdo é informativo e não substitui orientação jurídica.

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

A meta era 90% entre os 5 primeiros. O assistente vai usar só os embeddings.

- **O BM25 erra pelo vocabulário.** Ele só acha palavras iguais, e quem reclama não fala como a lei: a pergunta diz "pedir o dinheiro de volta" e o artigo diz "restituição da quantia paga". Os embeddings comparam o sentido.
- **Combinar as duas piorou.** A fusão por posição dá o mesmo peso às duas buscas, e aqui uma é muito mais fraca. Não ajustei os pesos, porque com 45 perguntas isso seria ajustar a busca à prova.
- **O erro que sobrou** é o da geladeira há mais de 30 dias na assistência. O art. 18 fala em "vício" não "sanado" e ficou logo atrás de outros com nota quase igual.

### Segundo conjunto

Depois de escolhida a busca, enviei mais 15 perguntas, em `avaliacao/perguntas-do-autor.toml`. Os artigos esperados foram definidos lendo a lei e registrados antes da medição. 13 têm resposta nos documentos:

| Busca | Certo em 1º | Entre os 3 primeiros | Entre os 5 primeiros |
| --- | --- | --- | --- |
| BM25, artigo inteiro | 2 (15%) | 5 (38%) | 8 (62%) |
| BM25, por parágrafo | 4 (31%) | 6 (46%) | 7 (54%) |
| **Embeddings** | **12 (92%)** | **13 (100%)** | **13 (100%)** |
| BM25 e embeddings | 7 (54%) | 9 (69%) | 10 (77%) |

A ordem entre as buscas se manteve em perguntas que não influenciaram a escolha.

### Limites desta medida

- As perguntas dos dois conjuntos são claras e bem escritas. Um consumidor irritado escreve com gíria, erro e história no meio, e o número deve ser menor.
- São 58 perguntas com resposta. Diferenças de uma ou duas não provam nada.
- A nota da busca não diz quando falta resposta. A melhor nota das perguntas sem resposta chega a 0,72, e a de algumas com resposta começa em 0,67. Quem recusa precisa ser a etapa de resposta.

### Como os embeddings são feitos

O modelo é o `gemini-embedding-2`, com 768 dimensões. Cada parágrafo ou inciso vira um vetor junto com o caput, e o artigo fica com a nota do seu melhor trecho. São 601 vetores, comparados em memória com NumPy, sem banco vetorial. Eles ficam gravados no repositório, então os testes e a avaliação rodam sem chave e sem gastar cota.

As 17 sem resposta, somando os dois conjuntos, serão usadas para medir se o assistente sabe dizer que não encontrou.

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

Se a base ou as perguntas mudarem, `python -m consumidor.vetorizar` refaz os vetores. Só esse comando precisa da variável `GEMINI_API_KEY`.

## Próximos passos

- [x] Incluir os PDFs e gerar a base
- [x] Escrever as perguntas de avaliação e medir a busca com BM25
- [x] Comparar BM25, embeddings e a combinação dos dois
- [ ] Gerar respostas com citação conferida
- [ ] Página web

## Licença

MIT. Feito por [Guilherme Santos](https://github.com/Guisantosss).
