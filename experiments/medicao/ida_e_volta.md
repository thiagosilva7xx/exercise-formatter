# Ida e volta (sem modelo, 1 coluna)

Contagens `exercícios / soluções / seções`. Diferença = exercícios da releitura do Word menos os da primeira leitura.

| PDF | 1ª leitura | releitura do .docx | releitura do .pdf | diferença (exerc.) |
| --- | --- | --- | --- | --- |
| Geometria Analitica - Ponto e Reta 3a serie.pdf | 49 / 49 / 17 | 49 / 49 / 17 | 57 / 49 / 9 | 0 |
| Geometria Euclidiana - Posicao Diedros e Plano Bissetor | 35 / 35 / 12 | 36 / 35 / 12 | 42 / 35 / 6 | 1 |
| Isomeria Geometrica e Optica - Guia Rapido.pdf | 15 / 0 / 12 | 15 / 0 / 11 | 15 / 0 / 1 | 0 |
| MHS Pendulo e Massa-Mola - Lista de Exercicios.pdf | 16 / 0 / 1 | 16 / 0 / 1 | 16 / 0 / 1 | 0 |
| Matematica Basica - Lista de Exercicios (do comeco).pdf | 1 / 0 / 0 | 1 / 0 / 0 | 1 / 0 / 0 | 0 |
| Simulado_ENEM_Mat_3serie.pdf | 18 / 0 / 0 | 18 / 0 / 0 | 18 / 0 / 0 | 0 |
| test_inline_fallback.pdf | 4 / 0 / 0 | 4 / 0 / 0 | 4 / 0 / 0 | 0 |
| test_scripts.pdf | 2 / 0 / 0 | 2 / 0 / 0 | 2 / 0 / 0 | 0 |
| test_solutions.pdf | 3 / 3 / 2 | 3 / 3 / 2 | 3 / 3 / 2 | 0 |

## Diagnóstico

- **Causa (corrigida para o .docx):** o leitor de DOCX não tinha título de seção nem gabarito (só o de PDF tem: o tamanho e o negrito da
  fonte). O Word de saída guardava "Gabarito" e os títulos como parágrafos comuns, então as soluções e os títulos numerados voltavam como
  exercícios (Geometria 112 / 0 / 0, Euclidiana 77 / 0 / 0, test_solutions 6 / 0 / 0). Agora a saída escreve o título de seção com o estilo
  `Provarq Section Title` (antes, `Exercise Formatter Section Title`; igual ao Normal), só esses dois estilos são título para o leitor de DOCX (um DOCX de outra origem não muda), e
  `run_docx` devolve as seções (antes as cortava do texto e as perdia).
- **Fragmentos "N)" (corrigido):** uma linha "3)" ou "10)" sozinha (o fim de uma fração) no meio de um item abria um exercício no leitor de DOCX
  (no PDF o leitor a protege como `formula_fragment`, e o Word não tem essa marca). O marcador `N)` agora exige texto na mesma linha. A Geometria
  voltou a 49 / 49 / 17. **Resto:** a Euclidiana ainda tem 1 item a mais, de um "3." sozinho na linha (o mesmo fim de fração, com ponto);
  um "N." sozinho continua valendo (o marcador do SAS vem sozinho: "01."), e filtrar pela sequência derrubaria a numeração que recomeça
  (21 a 25 duas vezes), então ficou como limitação. A Isomeria perde 1 seção.
- **Releitura do .pdf** gerado pelo LibreOffice: não melhora (Geometria 58 / 54 / 9): o PDF não tem estilo, e o título de seção da nossa
  saída tem a fonte do corpo (o leitor de PDF o reconhece pelo tamanho e pelo negrito). Fica como limitação.

