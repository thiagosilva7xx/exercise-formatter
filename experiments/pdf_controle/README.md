# Diagnóstico: caracteres de controle no texto de PDF

Três documentos de validação (não versionados) quebram a exportação para o
Word: o texto que o PyMuPDF extrai deles tem caracteres de controle
(U+0000–U+001F, fora tabulação e quebras de linha), que o XML 1.0 do
`.docx` proíbe. O JSON e a interface gráfica não são afetados.

`diagnosticar.py` é **só leitura**: mostra de onde vêm esses caracteres
(fonte, código, nome do glifo, mapa `ToUnicode`) e, com `--saida`,
renderiza recortes do que a página mostra em cada ponto. Não corrige nada.
Fica fora do pacote: nenhuma mudança em `src/`, nenhuma dependência nova em
`pyproject.toml` (ver `requirements.txt`).

```
python experiments/pdf_controle/diagnosticar.py ARQUIVO.pdf... \
    --saida C:\fora\do\projeto --symbol-ttf C:\Windows\Fonts\symbol.ttf
```

## O que o diagnóstico encontrou (outubro de 2026)

100 caracteres de controle em 32 pares (fonte, código), em três
documentos de três produtores diferentes. Nenhuma das fontes envolvidas
tem `ToUnicode`; o MuPDF, sem mapa e sem nome de glifo que reconheça,
devolve o próprio código.

| Produtor | Fonte | Ocorrências | Pista no PDF | O que a página mostra |
|---|---|---|---|---|
| Adobe InDesign 18.5 | `SymbolMT` (Type1/CFF, subconjunto) | 28 | `Differences` com nomes `gNNN` = índice do glifo na SymbolMT 5.01 do Windows | 8 operadores (+ − =) e 20 peças de parênteses e colchetes altos em volta de frações |
| Adobe InDesign 18.5 | `Taviraj-Light` (Type1/CFF, subconjunto) | 1 | `Differences` `/nobreakspace` (nome fora da Adobe Glyph List) | espaço não separável depois de uma fração |
| pdfTeX (MiKTeX) | Type3 `F42`, `F44`–`F48`, `F66` (bitmaps PK) | 37 | nenhuma: nomes `aNN` = o próprio código, sem nome de fonte | ligadura "fi" (18), travessão (12), meia-risca (1), aspas “ ” (3 + 3) — codificação T1 do LaTeX |
| xdvipdfmx | `CMEX10` (Type1/CFF) | 34 | sem `/Encoding` no PDF; a codificação embutida no programa CFF nomeia os glifos (`parenleftbig`, `vextendsingle`…) | 20 parênteses grandes (`\big`, `\bigg`) e 14 peças das barras verticais de um determinante |

Detalhes que pesam na decisão:

- **SymbolMT recodificada por objeto.** O InDesign numera os glifos de cada
  subconjunto a partir de 0x11, em ordem de uso: o mesmo código 0x1E é "−"
  num objeto de fonte e "+" em outro do mesmo documento. Uma tabela por
  (nome da fonte, código) erraria; uma por nome de glifo `gNNN` acertaria,
  mas só vale para a versão da SymbolMT de onde vieram os índices.
- **Type3 do pdfTeX sem nome.** As fontes se chamam só `F42` etc.; nada no
  PDF diz "Computer Modern" ou "T1". O resto do texto dessas fontes sai
  certo porque, de 0x20 para cima, a T1 coincide com o Latin-1.
- **CMEX10** é a única que uma tabela pelo nome da fonte resolveria
  (codificação OMX do TeX, fixa) — e os próprios nomes de glifo do
  programa embutido já dizem o símbolo.

Quantos dos 100 casos cada chave resolveria:

| Chave da tabela | Casos | Quais |
|---|---|---|
| nome da fonte + código | 34 | CMEX10 |
| + nome de glifo (`gNNN` da SymbolMT, `nobreakspace`) | 63 | + 28 SymbolMT, 1 Taviraj |
| + codificação T1 reconhecida nas Type3 do pdfTeX (heurística: produtor, Type3, nomes `aNN`) | 100 | + 37 do pdfTeX |

"Resolver" aqui é virar um caractere válido. As 20 peças de parêntese da
SymbolMT e as 14 de barra vertical da CMEX10 continuariam sendo peças: o
texto corrido não remonta um delimitador alto.
