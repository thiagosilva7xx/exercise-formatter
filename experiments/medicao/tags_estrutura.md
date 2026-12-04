# Árvore de estrutura marcada dos PDFs (`/StructTreeRoot`)

Medição, gerada por `experiments/medicao/tags_estrutura.py`; **nada foi mudado no parser, na confiança nem na janela**. Pergunta: as marcas de acessibilidade (`/Lbl`, `/LI`...) dizem onde estão os exercícios, e o parser concorda?

## Quais PDFs têm a árvore

| PDF | árvore | PyMuPDF vê (nível baixo) | tipos mais comuns |
| --- | --- | --- | --- |
| 2024_SISTEMATICA2_6oANO_prova.pdf.pdf (fora dos 17) | sim | xref: 934 0 R | `/Span` 393, `/LI` 279, `/Lbl` 279, `/LBody` 242, `/L` 109, `/Story` 107 |
| 2024_SISTEMATICA2_7oANO_prova.pdf.pdf | sim | xref: 840 0 R | `/Span` 454, `/LI` 275, `/Lbl` 275, `/LBody` 247, `/Story` 107, `/L` 105 |
| C5 - TEORIA.pdf | não | null | — |
| C5E1.pdf | não | null | — |
| C5E2.pdf | não | null | — |
| C6E1.pdf | não | null | — |
| C6E2.pdf | não | null | — |
| Cartão de Confirmação.pdf | não | null | — |
| Geometria Analitica - Ponto e Reta 3a serie.pdf | não | null | — |
| Geometria Euclidiana - Posicao Diedros e Plano Bissetor 1a s | não | null | — |
| Isomeria Geometrica e Optica - Guia Rapido.pdf | não | null | — |
| MHS Pendulo e Massa-Mola - Lista de Exercicios.pdf | não | null | — |
| Matematica Basica - Lista de Exercicios (do comeco).pdf | não | null | — |
| Simulado_ENEM_Mat_3serie.pdf | não | null | — |
| aquecimento-física-Fenômenos Ondulatórios-25-11-2021-e965db2 | sim | xref: 95 0 R | `/P` 241, `/LI` 107, `/LBody` 107, `/L` 41, `/Span` 35, `/Figure` 12 |
| edital-no-019-2023-resultado-final-do-concurso-seed-2022.pdf | sim | xref: 11 0 R | `/P` 34715, `/TD` 32613, `/TR` 3466, `/Table` 244, `/TBody` 244, `/Figure` 148 |
| lista_questoes_selecionadas_24-09-2026_19h20.pdf | sim | xref: 911 0 R | `/Text body` 292, `/Body Text.question-option-item` 104, `/Figure` 75, `/H4` 27, `/H3` 27, `/Span` 18 |

Com a árvore: **4 dos 17** reais (mais o SAS 6º ano, fora dos 17). Os outros não têm `/StructTreeRoot` (LaTeX/Word sem marcação, slides, imagem).

**PyMuPDF:** na 1.28.2 não há API para a árvore (não existe leitura de `StructElem`); só o catálogo pelo nível baixo (`xref_get_key`) mostra que a raiz existe. O texto de cada rótulo vem do pypdf, casando o `/MCID` do elemento com o conteúdo marcado (`BDC`...`EMC`) do fluxo da página. Quem fosse usar as marcas no programa precisaria do pypdf (hoje só do extra de conferência `pdfcheck`) ou de reescrever esse casamento sobre o PyMuPDF.

## Rótulos (`/Lbl`) por tipo

| PDF | `/Lbl` | número | letra | marcador ou vazio | outro |
| --- | --- | --- | --- | --- | --- |
| 2024_SISTEMATICA2_6oANO_prova.pdf.pdf | 279 | 55 | 220 | 4 | 0 |
| 2024_SISTEMATICA2_7oANO_prova.pdf.pdf | 275 | 55 | 220 | 0 | 0 |
| aquecimento-física-Fenômenos Ondulatórios-25-11-2021-e965db2 | 0 | 0 | 0 | 0 | 0 |
| edital-no-019-2023-resultado-final-do-concurso-seed-2022.pdf | 0 | 0 | 0 | 0 | 0 |
| lista_questoes_selecionadas_24-09-2026_19h20.pdf | 0 | 0 | 0 | 0 | 0 |

- `aquecimento-física-Fenômenos Ondulatórios-25-11-2021-e965db2`: listas (`/L`, `/LI`, `/LBody`) sem `/Lbl`: o número da lista não é um elemento marcado (`/LI` 107, `/L` 41, `/P` 241).
- `edital-no-019-2023-resultado-final-do-concurso-seed-2022.pdf`: sem elementos de lista (`/LI` 0, `/L` 0, `/P` 34715).
- `lista_questoes_selecionadas_24-09-2026_19h20.pdf`: sem elementos de lista (`/LI` 0, `/L` 0, `/P` 0).

## Os rótulos numéricos contra os exercícios do parser

### 2024_SISTEMATICA2_6oANO_prova.pdf.pdf (fora dos 17)

- rótulos numéricos nas marcas: **55**; exercícios (enunciados) do parser: **55**; alinhados por número e ordem: **55**.
- só nas marcas (o parser não tem exercício com esse número, no ponto da sequência): 0.
- só no parser (as marcas não têm rótulo): 0.
- rótulos de letra nas marcas (alternativas): **220**; alternativas que o parser achou: **220**.
- confiança do parser nos 55 exercícios: alta 26, baixa 1, média 28.
- exercícios de confiança **média ou baixa** (29): o número confere com um rótulo das marcas: 29.
- motivos (`issues`) desses exercícios: contém imagem (19); contém 2 imagens (4); 4 fração(ões) empilhada(s) em fonte comum reconstruída(s) a  (2); posição de subscrito/sobrescrito inferida pela geometria (PD (2).

### 2024_SISTEMATICA2_7oANO_prova.pdf.pdf

- rótulos numéricos nas marcas: **55**; exercícios (enunciados) do parser: **55**; alinhados por número e ordem: **55**.
- só nas marcas (o parser não tem exercício com esse número, no ponto da sequência): 0.
- só no parser (as marcas não têm rótulo): 0.
- rótulos de letra nas marcas (alternativas): **220**; alternativas que o parser achou: **220**.
- confiança do parser nos 55 exercícios: alta 28, média 27.
- exercícios de confiança **média ou baixa** (27): o número confere com um rótulo das marcas: 27.
- motivos (`issues`) desses exercícios: contém imagem (13); contém 2 imagens (6); posição de subscrito/sobrescrito inferida pela geometria (PD (4); texto possivelmente pertence a figura vetorial não reconheci (2).

## Leitura

- **Poucos PDFs, e só um com rótulo:** dos 17 reais, 4 têm a árvore; só o SAS do 7º ano (e o do 6º, fora dos 17) traz `/Lbl` com o número do exercício. O de física (`aquecimento`) tem listas sem `/Lbl`; o edital é tabela e parágrafo; a lista de questões usa `Text body` e cabeçalhos `H3/H4`. É **um** PDF de verdade com rótulos (dois, contando o 6º): **não dá para concluir nada geral**.
- **Nos dois SAS, as marcas e o parser dizem exatamente o mesmo:** os 55 números de exercício e as 220 letras de alternativa das marcas batem, um a um e na mesma ordem, com os 55 exercícios e as 220 alternativas do parser. Não há exercício que só um dos dois veja. Logo as marcas **não achariam erro** de número nem de limite aqui, e confirmam que a **confiança média** (27 de 55 no 7º, 29 de 55 no 6º) vem de outra coisa: imagem, fração reconstruída, sobrescrito inferido pela geometria (o `issues` acima), e não de dúvida sobre onde o exercício começa. Para a confiança média, a marca não ajudaria nesses PDFs.
- **Ressalva:** são **dois PDFs do mesmo gerador** (SAS, mesma editora), um deles fora dos 17: nenhum outro PDF real traz `/Lbl`. Concordância total em dois PDFs iguais não é evidência de que as marcas sirvam em geral (PDFs de outras origens costumam ter a árvore ausente, sem rótulo, ou errada).
- As marcas **não** foram usadas no programa. Se um dia forem, seria um sinal a mais para o eixo de estrutura (concordância entre o número marcado e o número lido), e só onde existir a árvore.
