# parser-atas-ses

Lê os PDFs das atas de registro de preços publicadas no PNCP e extrai o código
SES (catálogo de materiais da Secretaria de Saúde do DF) de cada item. Tem dois
scripts:

| Comando | Script | O que faz |
| --- | --- | --- |
| `extrai` | `extrai_codigo_ses.py` | A tabela de itens das atas da SEGES, com o código SES de cada item, achado no PDF |
| `investiga` | `investiga_atas.py` | Uma linha por ata: o modelo da tabela de itens e quantos itens têm código BR e código SES no PDF |

Este repositório não escolhe as atas: recebe o CSV delas e grava o resultado
onde for pedido. A seleção das atas e o cruzamento com as contratações ficam no
repositório `medicamentos-fdcc` (task `extracao-codigo-ses`).

## Instalação

```bash
python -m venv .venv
.venv/Scripts/python -m pip install -r requirements.txt   # Windows
.venv/bin/python -m pip install -r requirements.txt       # Linux
```

A única dependência é o `pypdf`, para ler o texto dos PDFs.

## Como rodar

De qualquer pasta, pelo `src/run-parser-atas-ses.sh`, que usa o Python do `.venv`:

```bash
bash src/run-parser-atas-ses.sh extrai \
  --atas atas.csv \
  --itens atas_itens_2025.csv.zip atas_itens_2026.csv.zip \
  --catalogo catalogo_sesdf.csv \
  --pdfs pdfs/ \
  --saida codigos_ses.csv \
  --unidade 926119

bash src/run-parser-atas-ses.sh investiga \
  --atas atas.csv --itens atas_itens_2025.csv.zip --catalogo catalogo_sesdf.csv \
  --pdfs pdfs/ --saida investigacao.csv
```

| Argumento | Conteúdo |
| --- | --- |
| `--atas` | CSV das atas no formato do arquivo `atas_{ano}` da SEGES (separado por `;`). Usa as colunas `numero_controle_pncp_ata`, `link_ata_pncp`, `id_compra`, `numero_ata_registro_preco` e as da unidade gerenciadora |
| `--itens` | Um ou mais arquivos `atas_itens_{ano}` da SEGES, em `.csv` ou `.csv.zip` |
| `--catalogo` | Catálogo de bens e insumos padronizados da SES-DF (`codigo_ses`, `codigo_br`), só para conferir os códigos |
| `--pdfs` | Pasta onde os PDFs ficam guardados. O que já está nela não é baixado de novo |
| `--saida` | CSV de saída, separado por `;`, em UTF-8 com BOM |
| `--unidade` | Só as atas desta unidade gerenciadora (UASG). Pode repetir. Sem ele, todas |

## Como funciona

1. **PDFs.** A página da ata (`https://pncp.gov.br/app/atas/{cnpj}/{ano}/{sequencial}/{sequencial_ata}`)
   se carrega pela API do PNCP. A chamada
   `GET https://pncp.gov.br/api/pncp/v1/orgaos/{cnpj}/compras/{ano}/{sequencial}/atas/{sequencial_ata}/arquivos`
   lista os arquivos da ata, e cada um traz a `url` de download. A lista e os
   PDFs ficam na pasta de `--pdfs`, com o nome `{cnpj}_{ano}_{sequencial}_{sequencial_ata}_{documento}.pdf`,
   e o texto extraído num `.txt` ao lado.
2. **Itens.** Os itens de cada ata vêm do arquivo de itens da SEGES, ligados pelo
   `numero_controle_pncp_ata`. O `id_compra` não serve para isso: vem vazio em
   parte dos itens. Itens excluídos ficam de fora.
3. **Código SES.** Nas atas da Secretaria de Saúde, a tabela de itens tem as
   colunas `ITEM | CÓDIGO SES | CÓDIGO BR | DESCRIÇÃO…`. Para cada item, o
   código SES é procurado, nesta ordem:
   - `linha_do_item`: a linha começa com o número do item, o código SES e o BR
     (`28 35934 294881 ILOPROSTA…`). Quando o item tem dois BRs
     (`333446 e 446467`), a linha traz o código SES seguido de "e", "ou" ou "/",
     e o BR fica numa linha vizinha;
   - `par_ses_br`: um só número aparece logo antes do BR no PDF;
   - `catalogo`: há vários números antes do BR, e só um deles é o código SES
     daquele BR no catálogo;
   - `ambiguo` ou `nao_encontrado`: o código SES fica vazio, e a coluna
     `candidatos` mostra os números achados antes do BR.

   A coluna `confere_catalogo` diz se o par SES/BR está no catálogo da SES
   (`sim`, `nao` ou `br_fora_do_catalogo`), sem contar zeros à esquerda. Ela
   serve de conferência e não muda o código extraído, que é sempre o que está
   no PDF.
4. **Saída de `extrai`.** Todas as colunas do arquivo de itens da SEGES, uma
   linha por item e fornecedor, e mais estas, no fim:

   | Coluna | Conteúdo |
   | --- | --- |
   | `id_compra_ata` | O `id_compra` da ata (o do item vem vazio em parte dos itens) |
   | `codigo_ses` | O código SES do item, como está no PDF |
   | `como_encontrado` | `linha_do_item`, `par_ses_br`, `catalogo`, `ambiguo` ou `nao_encontrado` |
   | `candidatos` | Os números achados antes do BR no PDF |
   | `confere_catalogo` | `sim`, `nao` ou `br_fora_do_catalogo` |
   | `arquivos_pdf` | Os PDFs da ata em que o item foi procurado |

## Modelos de ata (investigação de 02/12/2026)

As 133 atas das 97 contratações de medicamentos do GDF com ata seguem modelos
diferentes, um por órgão:

| Unidade gerenciadora | Atas | Modelo (`modelo_cabecalho`) |
| --- | --- | --- |
| Secretaria de Saúde (926119) | 91 | `ses_br`: código SES e código BR em todas |
| Fundação Hemocentro (926334) | 10 | `catmat`: só o código BR |
| Polícia Militar, Depto. de Saúde (926670) | 22 | Uma ficha por item, com a classificação da despesa: nem SES nem BR |
| Secretaria de Fazenda (974002) | 2 | `codigo_do_item`: a classificação da despesa, nem SES nem BR |
| Secretaria de Administração Penitenciária (928082) | 4 | `sem_codigo` |
| Secretaria de Trabalho (926210) | 4 | `sem_codigo` |

Por isso a extração vale, por enquanto, só para a Secretaria de Saúde.

## Limites conhecidos

- **Texto do PDF:** o `pypdf` reconstrói as colunas pela posição do texto. Se
  uma ata usar outro modelo de tabela ou vier escaneada (sem texto), os códigos
  não são achados e o item fica com `nao_encontrado`.
- **Código SES errado na fonte:** o código extraído é o do PDF, mesmo quando
  não confere com o catálogo. Há casos em que a coluna SES repete o código BR.
- **Investigação em atas sem código SES:** num modelo `catmat`, um número que
  apareça antes do BR pode ser contado como código SES. A investigação de
  02/12/2026 achou um caso assim na Fundação Hemocentro.
- **Mesma ata, vários fornecedores:** um arquivo do PNCP pode reunir as atas de
  vários fornecedores (90081/2025A, C, D…). O item é procurado no texto de
  todos os arquivos da ata.

## Testes

```bash
.venv/Scripts/python -m unittest discover -s tests -v
```

Usam trechos reais dos PDFs e não acessam a rede.
