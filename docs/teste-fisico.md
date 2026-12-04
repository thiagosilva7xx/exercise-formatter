# Teste físico do Provarq (Windows, outro computador)

Objetivo: confirmar que o pacote abre e funciona num Windows **sem Python, sem Office, sem
LibreOffice e sem VC++ Redistributable instalados** (o pacote não exige nenhum deles). Use só os arquivos listados abaixo, que vêm do repositório (são de
teste, sem conteúdo de documento real).

O pacote é o **onedir** (a pasta `Provarq\`, com o conversor de PDF dentro). O arquivo
único (onefile) **não é suportado nesta versão** e não faz parte deste teste.

A janela tem quatro abas, na barra do alto: **1  Arquivos**, **2  Exercícios**,
**3  Modelo e campos** e **4  Exportar**. Os nomes de botões e campos abaixo são os que aparecem
na tela. O `--gui-selftest` do pacote percorre o mesmo fluxo sem janela visível (12 etapas); este
roteiro cobre o que ele não pode ver: a janela de verdade, o SmartScreen/antivírus, o Word e o
leitor de PDF.

## 0. Que pacote é este

Confira, antes de começar, que o que você copiou é o que foi construído (PowerShell:
`Get-FileHash <arquivo> -Algorithm SHA256`). Construído a partir da versão de
entrega, em 2026-11-15, **sem** `--release`; a suíte de testes tinha 3539 passando e 16 ignorados,
e os autotestes do pacote (`--self-test` com um DOCX e com um PDF, `--self-test-pdf`,
`--gui-selftest`) e `--licenses` responderam OK no computador em que ele foi construído:

| Pacote | Tamanho | SHA-256 |
| --- | --- | --- |
| `Provarq_onedir.zip` (pasta `Provarq\`, 2.634 arquivos, ≈ 525 MiB descompactada) | 212.254.592 bytes (≈ 202 MiB) | `2257338BC58DF0CC7C80281323F908C660D8A98E37519A29DCC215BA0C2C86AE` |

Os mesmos valores, com data e hora, estão em `SHA256SUMS.txt`, ao lado do pacote. O pacote não traz modelo de linguagem nem servidor.

## 1. Neste computador: o que copiar (pendrive)

Crie uma pasta `teste-fisico` no pendrive e copie:

- [ ] **onedir** — `Provarq_onedir.zip` (ou a pasta inteira `dist\onedir\Provarq\`;
      tem de ir **a pasta toda**, o `.exe` sozinho não funciona)
- [ ] `SHA256SUMS.txt`
- [ ] estes 4 arquivos, numa subpasta `amostras`:
  - `tests\fixtures\txt\prova_completa_dot.txt` (3 exercícios)
  - `tests\fixtures\docx\test_exam.docx` (2 exercícios)
  - `tests\fixtures\pdf\test_solutions.pdf` (6: 3 enunciados e 3 soluções)
  - `tests\fixtures\pdf\test_inline_fallback.pdf` (4, com fórmulas no meio do texto)
- [ ] (opcional, para o teste 4) `tests\fixtures\pdf\test_scripts.pdf` (2 exercícios, com
      subscritos e sobrescritos)
- [ ] (para o teste 7) `exemplo_com_tabela.docx`, que vem na pasta `amostras` dos pacotes (2 exercícios;
      o primeiro traz uma tabela de notas: Aluno/Nota, Ana 8, Bruno 6). Não é do repositório: foi gerado
      por código e não tem conteúdo de documento real.

## 2. No outro computador

- [ ] Copie `teste-fisico` para a área de trabalho (disco local, não rode do pendrive). Se levou o
      `.zip`, extraia tudo (botão direito → *Extrair tudo…*) antes de abrir.
- [ ] **Não** use "Executar como administrador" em nenhum teste.
- [ ] Anote a versão do Windows (`Win + R` → `winver`) e o antivírus em uso.
- [ ] Confira o SHA-256 do `.zip` contra a seção 0.

**O executável não é assinado.** Por isso o Windows pode mostrar o aviso do **SmartScreen**
("O Windows protegeu o computador") ou do **Microsoft Defender** ao abrir o `Provarq.exe`;
isso é esperado e não é falha do teste. Registre **se o aviso apareceu e como foi liberado**
(*Mais informações → Executar assim mesmo*; *Propriedades do arquivo → Desbloquear*; ou exceção no
antivírus). Se o Defender pôr o arquivo em quarentena, anote o nome da detecção.

Na abertura, observe e anote:

| O que observar | Onde anotar |
| --- | --- |
| **SmartScreen/Defender** (executável sem assinatura): apareceu? Foi preciso "Mais informações → Executar assim mesmo"? Como foi liberado? | tabela, linha 1 |
| **Antivírus**: bloqueou, pôs em quarentena ou examinou antes de abrir? | tabela, linha 1 |
| **Sem administrador**: abriu e exportou sem pedir senha de administrador? | tabela, linha 1 |
| **Tempo de abertura**: do duplo-clique até a janela aparecer (cronometre; esperado: ≈ 1 s) | tabela, linha 1 |

## 3. Os 8 testes

1. **Abrir a interface.** Duplo-clique em `Provarq\Provarq.exe`.
   A janela "Provarq — beta 1.0" abre na aba **1  Arquivos**, com os botões
   *Escolher arquivo…* e *Remover da sessão* e a lista *Recentes*; as outras três abas
   (**2  Exercícios**, **3  Modelo e campos**, **4  Exportar**) abrem ao clicar, sem erro. Os menus são
   *Arquivo* (*Escolher arquivo…*, *Gerar*, *Sair*) e *Exibir → Tema* (*Automático*, *Claro*, *Escuro*).
   Feche pelo X ou por *Arquivo → Sair*: sem erro e sem processo sobrando (Gerenciador de Tarefas).
2. **Ler um TXT, um DOCX e um PDF.** Aba **1  Arquivos** → *Escolher arquivo…* (ou `Ctrl+O`) →
   escolha o arquivo. A linha dele aparece na tabela (*Arquivo*, *Formato*, *O que foi lido*,
   *Texto introdutório*) e a barra de status diz o resumo. Depois, na aba **2  Exercícios**, a tabela
   (*Incluir*, *Arquivo*, *Nº*, *Tipo*, *Primeira linha*, *Problemas*, *Conf.*, *Confiança*) deve ter:
   `prova_completa_dot.txt` → 3 exercícios; `test_exam.docx` → 2; `test_solutions.pdf` → 6, com as 3
   soluções **desmarcadas** (☐) em *Incluir*; `test_inline_fallback.pdf` → 4 (a coluna *Problemas*
   avisa as fórmulas). Os botões *Marcar tudo*, *Desmarcar tudo* e *Só enunciados* mudam a seleção; o
   clique na coluna *Incluir* (ou a barra de espaço) liga e desliga um exercício; *▲ Subir* e
   *▼ Descer* mudam a *Ordem de saída*.
3. **Gerar Word, PDF e JSON.** Aba **3  Modelo e campos**: deixe em *Sem modelo (padrão do
   programa)* (o fluxo com modelo é coberto pelo `--gui-selftest`; use um modelo seu só se quiser).
   Aba **4  Exportar**: em *Formatos* marque *Word (.docx)* e *PDF (.pdf)* (e *JSON (.json)*
   se quiser); em *Layout* teste *Colunas* (*1 coluna* / *2 colunas*), *Fórmulas* (*automático*,
   *só texto*, *imagens*) e *Figuras como imagem*; em *Pasta de saída* use *Escolher pasta…* (uma pasta
   vazia) ou deixe *Ao lado do arquivo*. Clique em *Gerar*: a barra de status diz «Pronto: …» e a
   linha de baixo «Gerado em …»; *Abrir arquivo* e *Abrir pasta* passam a funcionar.
4. **Abrir os `.docx` gerados no Word sem pedido de reparo.** Abra cada `.docx` gerado:
   não pode aparecer "o Word encontrou conteúdo ilegível". Em `test_scripts.pdf`, confira
   o subscrito/sobrescrito no lugar certo (a com n+1 embaixo, 3 com n−1 em cima); em
   `test_inline_fallback.pdf`, 3 das 4 linhas de fórmula aparecem como imagem.
5. **PDF de saída sem Office.** Abra o PDF gerado em qualquer leitor de PDF: texto
   legível, imagens das fórmulas no lugar, o número de páginas que o Word teria.
   O computador **não** pode ter Word nem LibreOffice: o pacote leva o conversor dentro.
6. **Caminho com acento e espaço.** Copie o onedir e as `amostras` para uma pasta chamada
   `Prova de Matemática – ção` e repita os testes 2 e 3 de lá, escolhendo e gravando os
   arquivos nessa pasta.
7. **DOCX com tabela.** Aba **1  Arquivos** → *Escolher arquivo…* → `exemplo_com_tabela.docx`.
   Na aba **2  Exercícios**: 2 exercícios; o texto da tabela (`Aluno`, `Nota`, `Ana`, `8`, `Bruno`, `6`)
   **aparece** no exercício 1 (coluna *Primeira linha* e, ao selecionar a linha, em *Detalhe do
   exercício selecionado*), e a coluna *Problemas* dele mostra o aviso «texto de tabela linearizado:
   confira a ordem» (alargue a coluna se cortar). Na aba **4  Exportar**, *Gerar* o Word e confira que o texto
   da tabela está no `.docx` (como texto corrido, na ordem das células).
8. **Fechar a janela no meio de uma leitura.** Na aba **1  Arquivos**, *Escolher arquivo…* com um
   arquivo grande (um PDF de várias páginas) e, **enquanto o programa ainda lê** (barra de progresso ao
   lado do status), feche a janela no X. Esperado: a janela some sem mensagem de erro e, no
   Gerenciador de Tarefas, **não** sobra `Provarq.exe` nem `soffice.exe` (espere ~5 s).

## 4. Resultado

Preencha: **Windows** (versão/compilação): ______________  **Antivírus**: ______________
**Usuário**: [ ] padrão [ ] administrador  **Data**: ______________

Marque **OK**, **FALHOU** ou **N/A** e escreva o que viu (mensagem exata de qualquer erro).

**Resultado esperado:** os 8 testes em **OK**, com uma ressalva esperada: o **SmartScreen/Defender**
pode avisar na abertura por o executável não ser assinado (registre na linha 1 se apareceu e como
foi liberado).

| # | Teste | Resultado | Observações |
| --- | --- | --- | --- |
| 1 | Abrir a interface (SmartScreen/Defender: apareceu? como liberou? antivírus, sem administrador, tempo em s) | | |
| 2 | Ler TXT / DOCX / PDF (abas 1 e 2; contagens esperadas) | | |
| 3 | Gerar Word, PDF e JSON (aba 4) | | |
| 4 | `.docx` abre no Word sem pedido de reparo | | |
| 5 | PDF de saída sem Office | | |
| 6 | Caminho com acento e espaço | | |
| 7 | DOCX com tabela: o texto da tabela aparece, com aviso «texto de tabela linearizado» | | |
| 8 | Fechar a janela durante uma leitura: sem erro e sem processo sobrando | | |

Tempo de abertura (s): ______ ______ ______

Se algo falhar: anote a mensagem, tire uma foto da tela e **não** feche a janela de erro antes
de anotar; o que importa é o texto exato.
