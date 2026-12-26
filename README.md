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

Primeira medição, com as 45 que têm resposta:

| Busca | Certo em 1º | Entre os 3 primeiros | Entre os 5 primeiros |
| --- | --- | --- | --- |
| BM25, artigo inteiro | 19 (42%) | 27 (60%) | 30 (67%) |
| BM25, por parágrafo | 21 (47%) | 27 (60%) | 30 (67%) |

A meta é 90% entre os 5 primeiros, então o BM25 sozinho não basta. Ele só acha palavras iguais, e quem reclama não fala como a lei: a pergunta diz "pedir o dinheiro de volta" e o artigo diz "restituição da quantia paga". A próxima etapa testa embeddings, que comparam o sentido.

Não acrescentei sinônimos tirados dessas perguntas, porque isso aumentaria o número sem melhorar a busca para perguntas novas. Com 45 perguntas, uma diferença de uma ou duas não prova que um jeito é melhor que o outro.

As 15 sem resposta serão usadas para medir se o assistente sabe dizer que não encontrou.

## Rodando

Precisa de Python 3.11 ou mais novo.

```bash
python -m venv .venv
source .venv/bin/activate        # no Windows: .venv\Scripts\activate
pip install -r requirements-dev.txt
pytest
python -m consumidor.preparar    # lê data/pdfs e grava data/artigos.json
python -m consumidor.avaliar     # mede a busca e lista os erros
```

## Próximos passos

- [x] Incluir os PDFs e gerar a base
- [x] Escrever as perguntas de avaliação e medir a busca com BM25
- [ ] Comparar BM25, embeddings e a combinação dos dois
- [ ] Gerar respostas com citação conferida
- [ ] Página web

## Licença

MIT. Feito por [Guilherme Santos](https://github.com/Guisantosss).
