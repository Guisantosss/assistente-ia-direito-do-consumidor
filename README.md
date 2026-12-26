# Consumidor com fonte

Assistente que responde dúvidas de direito do consumidor e mostra o artigo da lei que sustenta cada resposta. **Em construção:** por enquanto, o projeto lê os PDFs e separa o texto por artigo.

O conteúdo é informativo e não substitui orientação jurídica.

## Leitura dos PDFs

O artigo é a unidade de citação, então a base é organizada por artigo, e cada parágrafo guarda a página do PDF em que está.

- **Só abre o próximo artigo da sequência.** Uma linha que começa com "Art. 18" no meio do artigo 7 é uma referência, e não um artigo novo.
- **Cada documento tem um gabarito.** O arquivo `data/documentos.toml` diz quais artigos devem existir. Se faltar ou sobrar algum, o preparo para com erro.
- **Texto quebrado é recusado.** Alguns PDFs guardam "uti l iza" no lugar de "utiliza", o que estragaria a busca sem dar nenhum aviso.

## Rodando

Precisa de Python 3.11 ou mais novo.

```bash
python -m venv .venv
source .venv/bin/activate        # no Windows: .venv\Scripts\activate
pip install -r requirements-dev.txt
pytest
python -m consumidor.preparar    # lê data/pdfs e grava data/artigos.json
```

Os PDFs ainda não estão no repositório, então o último comando para com erro até eles serem incluídos em `data/pdfs/`.

## Próximos passos

- [ ] Incluir os PDFs e gerar a base
- [ ] Escrever as perguntas de avaliação e medir a busca com BM25
- [ ] Comparar BM25, embeddings e a combinação dos dois
- [ ] Gerar respostas com citação conferida
- [ ] Página web

## Licença

MIT. Feito por [Guilherme Santos](https://github.com/Guisantosss).
