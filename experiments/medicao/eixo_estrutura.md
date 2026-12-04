# Eixo de estrutura da confiança (etapa 7A)

Gerado por `experiments/medicao/eixo_estrutura.py`. **Só medição**: a confiança do exercício (`confidence`) e o critério de consulta do árbitro não mudaram. Eixos e sinais: `experiments/arbitro_llm/structure_axis.py`.

## PDFs reais com gabarito: Isomeria (15 exercícios: 5 errados do CSV + 10 "Questão N" certas)

**Insuficiente para concluir** (um PDF, 15 casos, e os sinais foram propostos olhando justamente esse PDF): a tabela só mostra onde os 15 caem.

| faixa de estrutura | certos | errados | % errados | confiança atual (certos / errados) |
| --- | --- | --- | --- | --- |
| alta | 9 | 0 | 0% | high: 4, medium: 5 / - |
| media | 1 | 0 | 0% | medium: 1 / - |
| baixa | 0 | 5 | 100% | - / high: 2, medium: 3 |

| exercício | rótulo certo | confiança atual | leitura | estrutura | sinais de estrutura |
| --- | --- | --- | --- | --- | --- |
| 1. Em cada C da dupla, o ligante de maio | errado | high | alta | baixa | estilo_minoritario, sem_alternativas |
| 2. Prioritários do mesmo lado: Z (zusamm | errado | medium | media | baixa | estilo_minoritario, sem_alternativas |
| 1. Descarte os carbonos de dupla ou trip | errado | high | alta | baixa | estilo_minoritario, sem_alternativas, texto_de_instrucao |
| 2. Descarte –CH3 e –CH2– (têm H repetido | errado | medium | media | baixa | estilo_minoritario, sem_alternativas, texto_de_instrucao |
| 3. Nos que sobraram, compare os 4 grupos | errado | medium | media | baixa | estilo_minoritario, sem_alternativas |
| Questão 1 Fácil Qual composto apresenta  | certo | medium | media | alta | - |
| Questão 2 Fácil Considere os compostos:  | certo | medium | media | alta | - |
| Questão 3 Médio Sobre o cis- e o trans-1 | certo | high | alta | alta | - |
| Questão 4 Médio O ácido butenodioico (HO | certo | high | alta | alta | - |
| Questão 5 Fácil Quantos carbonos quirais | certo | medium | media | alta | - |
| Questão 6 Médio Uma substância tem 3 car | certo | high | alta | alta | - |
| Questão 7 Médio A talidomida, usada entr | certo | high | alta | alta | - |
| Questão 8 Médio Os aminoácidos alanina,  | certo | medium | media | media | sem_alternativas |
| Questão 9 Médio O 3-metilpent-1-eno, CH2 | certo | medium | media | alta | - |
| Questão 10 Desafio O ácido tartárico, HO | certo | medium | media | alta | - |

## Train e val (nenhum exercício errado): alarme falso do eixo

| conjunto | exercícios | estrutura média | estrutura baixa | leitura média | confiança atual média ou baixa |
| --- | --- | --- | --- | --- | --- |
| train | 1994 | 306 | 0 | 298 | 541 |
| val | 358 | 102 | 0 | 58 | 136 |

Sinais de estrutura disparados em exercícios certos (train e val):

| sinal | train | val |
| --- | --- | --- |
| numeracao | 278 | 102 |
| sem_alternativas | 28 | 0 |
