# Provarq

Ferramenta que lê listas de exercícios de Matemática em **TXT, Word (.docx) e PDF**, identifica o que é cada exercício e permite **montar uma prova nova** no modelo da sua escola, em Word ou PDF.

O Provarq **não resolve exercícios**, não corrige o texto e não altera o conteúdo original. Funciona no seu computador, **sem internet**.

Projeto do Trabalho de Conclusão de Curso em Licenciatura em Matemática da Universidade Federal do Amapá (UNIFAP). O nome do pacote Python é `exercise_formatter`.

## Para que serve

Listas e provas chegam em formatos diferentes, e copiar as questões para o modelo da escola quebra frações, expoentes e figuras. O Provarq lê o arquivo, separa preâmbulo, seções, exercícios, enunciados e alternativas, e reorganiza tudo no modelo de prova do professor, com os cabeçalhos e as margens da escola preservados.

Cada exercício recebe um nível de **confiança** (alta, média ou baixa) e, quando algo é duvidoso, um **aviso**. A ferramenta mostra a dúvida, nunca decide em silêncio: confira sempre os exercícios marcados.

## Baixar e usar (Windows)

1. Na página de [Releases](https://github.com/thiagosilva7xx/exercise-formatter/releases), baixe `Provarq_onedir.zip` (cerca de 200 MB; 525 MiB depois de extraído).
2. Confira o SHA-256 do arquivo com o valor que está na página da versão:
   `Get-FileHash Provarq_onedir.zip -Algorithm SHA256`
3. Extraia o zip e abra `Provarq.exe`. Não é preciso instalar Python, Word nem LibreOffice.

O programa não tem assinatura digital, então o Windows pode mostrar o aviso do SmartScreen: escolha "Mais informações" e depois "Executar assim mesmo".

Na janela, carregue um ou mais arquivos, escolha os exercícios e a ordem e, na aba **4 Exportar**, marque **Word (.docx)** ou **PDF (.pdf)** e clique em **Gerar**.

## Usar o código

Requisitos: Python 3.11 ou mais novo.

```
pip install -e ".[docx,gui,pdfin]"
python -m exercise_formatter lista.txt
```

O comando escreve na saída padrão um JSON com a estrutura encontrada, a confiança e os avisos de cada exercício. Para gerar o Word ou o PDF, use `--output-docx` ou `--output-pdf`. `python -m exercise_formatter --help` lista todas as opções.

Os extras são opcionais: `docx` (ler e escrever Word), `pdfin` (ler PDF) e `gui` (interface gráfica).

## Como funciona

O programa é dividido em camadas, e cada uma só depende do que pode:

| Camada | Pasta | O que faz |
| --- | --- | --- |
| Domínio | `domain/` | Estruturas de dados: exercício, enunciado, alternativa, bloco. Não depende de nenhuma outra camada. |
| Extração | `extraction/` | Um extrator por formato (TXT, DOCX, PDF) que devolve o texto bruto. |
| Análise | `parsing/` | Acha os limites de cada exercício, separa enunciado e alternativas e atribui a confiança. |
| Saída | `output/` | Gera JSON, Word e PDF a partir do domínio. |
| Pipeline | `pipeline/` | Conecta as etapas; é por ele que a linha de comando e a interface executam o fluxo. |

A leitura de PDF é a parte mais trabalhosa: o PDF guarda a posição dos caracteres, e não a estrutura. Por isso sobrescritos, subscritos, frações empilhadas e figuras são reconhecidos por geometria (`extraction/pdf_*.py`).

Uma invariante guia o projeto: **todo caractere do documento original precisa aparecer em algum bloco do resultado**. Os testes e um verificador de perda conferem isso.

## Testes

```
pip install pytest
pytest
```

A versão de entrega tem mais de 3.500 testes automatizados. Os testes que dependem de programas externos, como o Microsoft Word, são ignorados quando eles não existem.

## Limitações

- Lê só PDF com texto selecionável, sem OCR.
- Tabelas do Word são lidas como texto linearizado, com aviso.
- Em PDF, fórmulas com raiz quadrada a partir da segunda linha de um enunciado e gráficos vetoriais em páginas de duas colunas podem sair com o recorte incompleto.
- Os resultados foram medidos em documentos de Matemática em português; fora disso, a leitura pode falhar.

Detalhes em `docs/limitacoes-conhecidas.md`.

## Licença

AGPL-3.0-or-later (veja `LICENSE`). A escolha vem da biblioteca PyMuPDF, usada para ler PDF, que tem essa licença.

## Como citar

PAULA, Thiago Silva de. **Provarq: desenvolvimento de uma ferramenta computacional para extração e reorganização de listas de exercícios de Matemática**. Trabalho de Conclusão de Curso (Licenciatura em Matemática) — Universidade Federal do Amapá, Macapá, 2026.
