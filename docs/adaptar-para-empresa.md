# Como adaptar para uma empresa

O assistente não é treinado com os documentos. Ele **consulta** os documentos na hora de responder. Por isso, trocar de assunto é trocar os PDFs e refazer o índice, sem treinar nada.

Exemplo usado aqui: o regimento interno de um condomínio.

> O projeto é de [Guilherme Santos](https://github.com/Guisantosss), com todos os direitos reservados. Para usar em uma empresa, [peça autorização](../LICENSE) antes.

## Antes de começar: o documento serve?

Hoje o código separa o texto por **artigo**, como em uma lei.

| Documento | Funciona hoje? |
| --- | --- |
| Regimento ou estatuto com "Art. 1º", "Art. 2º"... em ordem | Sim, com os ajustes abaixo |
| O mesmo, mas escrito "Artigo 1º" | Não. Precisa ajustar a regra `ARTIGO` em `consumidor/artigos.py` |
| Contrato com "Cláusula primeira" | Não. Precisa de um novo jeito de separar o texto |
| Manual ou política com itens "1.", "2.1" ou só títulos | Não. Precisa de um novo jeito de separar o texto |
| PDF escaneado (foto do papel) | Não. Precisa passar por um leitor de imagem (OCR) antes |

Quando o documento não serve, o preparo para com erro. Ele não publica uma base pela metade.

## Jeito 1: fazer à mão

1. **Copie o projeto para um repositório privado.** Este aqui é público, e documento de empresa não pode ficar nele. Não use o botão Fork, porque a cópia também seria pública.
2. **Instale** como está em [Rodando](detalhes-tecnicos.md#rodando).
3. **Troque os PDFs** em `data/pdfs/`.
4. **Descreva cada PDF** em `data/documentos.toml`, no lugar das leis:

   ```toml
   [[documento]]
   id = "regimento"
   titulo = "Regimento Interno"
   norma = "Regimento de 2025"
   arquivo = "regimento.pdf"
   fonte = "https://endereco-do-documento/regimento.pdf"  # link que aparece na resposta
   ultimo_artigo = 42   # número do último artigo
   com_letra = []       # artigos como "12-A", se houver
   ```

5. **Separe os artigos** e confira o resultado em `data/artigos.json`:

   ```bash
   python -m consumidor.preparar
   ```

6. **Refaça o índice da busca.** Precisa da variável `GEMINI_API_KEY`:

   ```bash
   python -m consumidor.vetorizar
   ```

7. **Troque os textos que falam de lei:**
   - `consumidor/questoes.py`: a instrução que prepara a busca.
   - `consumidor/responder.py`: `INSTRUCAO`, `RECUSA` e `LIMITE`.
   - `public/index.html` e `public/pagina.js`: títulos, botões, tipos de problema e links.
   - `public/exemplos.json`: os exemplos prontos, que são do consumidor.
8. **Teste no computador:**

   ```bash
   python -m consumidor.responder "Posso fazer obra no sábado?"
   python ferramentas/pagina_local.py
   ```

9. **Escreva umas 20 perguntas reais** com a resposta certa ao lado e confira uma por uma. As perguntas em `avaliacao/` e parte dos testes são sobre o CDC e precisam ser trocadas também.
10. **Publique** na Vercel, com a `GEMINI_API_KEY` nas variáveis do projeto.

Quando o documento mudar, repita os passos 3 a 6, confira as respostas e publique de novo.

### Dois tropeços comuns

- **"Texto quebrado" em um PDF bom.** Horários como "8h às 17h" contam como letra solta. Acrescente o `h` em `LETRAS_SOLTAS_VALIDAS`, no arquivo `consumidor/pdf.py`.
- **Data e assinaturas grudadas no último artigo.** O código só reconhece o fim do texto quando ele começa com "Brasília, ...". Ajuste a regra `ASSINATURA` em `consumidor/artigos.py` para a cidade do documento.

## Jeito 2: pedir para o Claude

O Claude faz os passos 3 a 9, inclusive a parte de código quando o documento não vem em artigos. A pessoa cuida do que depende dela:

1. **Abra o repositório privado** no Claude Code e coloque os PDFs em `data/pdfs/`.
2. **Peça:**

   > Adapte este projeto para responder com base nos documentos de `data/pdfs`, seguindo `docs/adaptar-para-empresa.md`. Quem vai usar são os moradores. Se o documento não vier separado por artigo, mude a separação e crie testes para ela. No fim, teste com as minhas 20 perguntas e me mostre os erros. Não publique antes de eu aprovar.

3. **Mande as 20 perguntas** com as respostas certas. Só quem conhece a empresa sabe quais são.
4. **Confira as respostas** e aprove a publicação.

## Antes de usar com documentos internos

- **Login.** O site de hoje é aberto: qualquer pessoa com o endereço pode perguntar e ver os trechos.
- **Gemini pago.** Na versão gratuita, o Google pode usar o que recebe para melhorar os produtos dele, e pede para não enviar informação confidencial ([termos](https://ai.google.dev/gemini-api/terms)).
- **Vercel paga.** O plano gratuito é só para uso pessoal e não comercial ([termos](https://vercel.com/legal/terms)).
- **Responsável pela conferência.** O assistente ajuda a achar a regra, mas ainda erra. Alguém da empresa precisa revisar os testes.
