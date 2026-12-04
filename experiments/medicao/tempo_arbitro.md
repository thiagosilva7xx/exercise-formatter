# Tempo do árbitro por documento (servidor falso, CPU)

Gerado por `tools/medir_tempo_arbitro.py`. Latência do servidor falso: **0.3 s por consulta**; teto: 120 consultas por documento. Máquina: AMD64 Family 25 Model 80 Stepping 0, AuthenticAMD, 12 CPUs lógicas, Python 3.14.7. **Sem modelo real:** a medição com o modelo é da etapa 7B (a latência de um modelo de 1,5 a 3 B em CPU é um número a medir).

| PDF | elegíveis | feitas (teto) | cortadas | falhas | ler o PDF (s) | árbitro a mais (s) | por consulta (s) | sem o teto (s, estimado) |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| 2024_SISTEMATICA2_6oANO_prova.pdf.pdf | 43 | 43 | 0 | 0 | 23.2 | 13.7 | 0.32 | 14 |
| 2024_SISTEMATICA2_7oANO_prova.pdf.pdf | 43 | 43 | 0 | 0 | 17.4 | 13.0 | 0.30 | 13 |
| C5 - TEORIA.pdf | 8 | 8 | 0 | 0 | 1.1 | 2.4 | 0.30 | 2 |
| C5E1.pdf | 30 | 30 | 0 | 0 | 0.5 | 9.1 | 0.30 | 9 |
| C5E2.pdf | 32 | 32 | 0 | 0 | 0.8 | 9.7 | 0.30 | 10 |
| C6E1.pdf | 50 | 50 | 0 | 0 | 1.3 | 15.1 | 0.30 | 15 |
| C6E2.pdf | 41 | 41 | 0 | 0 | 1.0 | 12.4 | 0.30 | 12 |
| Geometria Analitica - Ponto e Reta 3a serie.pdf | 107 | 107 | 0 | 0 | 0.9 | 32.3 | 0.30 | 32 |
| Geometria Euclidiana - Posicao Diedros e Plano B | 70 | 70 | 0 | 0 | 0.5 | 21.2 | 0.30 | 21 |
| Isomeria Geometrica e Optica - Guia Rapido.pdf | 35 | 35 | 0 | 0 | 0.4 | 10.6 | 0.30 | 11 |
| MHS Pendulo e Massa-Mola - Lista de Exercicios.p | 13 | 13 | 0 | 0 | 0.1 | 3.9 | 0.30 | 4 |
| Matematica Basica - Lista de Exercicios (do come | 93 | 93 | 0 | 0 | 0.9 | 28.1 | 0.30 | 28 |
| Simulado_ENEM_Mat_3serie.pdf | 7 | 7 | 0 | 0 | 0.5 | 2.1 | 0.30 | 2 |
| aquecimento-física-Fenômenos Ondulatórios-25-11- | 11 | 11 | 0 | 0 | 0.7 | 3.3 | 0.30 | 3 |
| edital-no-019-2023-resultado-final-do-concurso-s | 1684 | 120 | 1564 | 0 | 69.1 | 44.3 | 0.37 | 622 |
| lista_questoes_selecionadas_24-09-2026_19h20.pdf | 48 | 48 | 0 | 0 | 0.6 | 14.5 | 0.30 | 14 |

Total: 16 PDFs; ler: 119 s; árbitro a mais: 236 s (198% do tempo de leitura); consultas cortadas pelo teto: 1564.
Sem o teto, o total estimado do árbitro seria 813 s (o teto o limita a 236 s).
Pior documento com o teto: edital-no-019-2023-resultado-final-do-concurso-seed-2022.pdf, 44 s a mais. Com 120 consultas por documento e uma latência de L segundos por consulta, o pior caso é cerca de 120 x L s a mais por documento.
