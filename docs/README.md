# Documentação do Provarq

Índice para quem lê o projeto de fora. O resumo do programa, como instalar e um exemplo estão no [`README.md`](../README.md) da raiz.

## O programa e o método

| documento | o que traz |
| --- | --- |
| [`manual-completo.md`](manual-completo.md) | o manual: arquitetura em camadas, formatos de entrada e saída, leitura de PDF e de Word, modelos de prova, a janela, a linha de comando e o empacotamento |
| [`limitacoes-conhecidas.md`](limitacoes-conhecidas.md) | o que o programa não faz ou faz com ressalva, com a medição que sustenta cada limite |
| [`decisoes-de-projeto.md`](decisoes-de-projeto.md) | as justificativas que estavam nos comentários do código (o código guarda só uma descrição curta por classe), agrupadas por módulo |
| [`medicao.md`](medicao.md) | como o programa é medido: corpus sintético, PDFs reais, gabarito de contagens, critérios de aceite |
| [`formato_gt.md`](formato_gt.md) | o formato do gabarito (ground truth) das provas sintéticas |
| [`gold_blocos_reais.md`](gold_blocos_reais.md) | o gabarito por bloco dos PDFs reais (`gold_blocos_reais.csv`): quem rotulou, como foi revisado e o que fica de fora da avaliação |
| [`teste-fisico.md`](teste-fisico.md) | roteiro para conferir o pacote em pasta num Windows limpo |
| [`../packaging/README.md`](../packaging/README.md) | como o pacote em pasta é gerado |
| [`../experiments/arbitro_llm/README.md`](../experiments/arbitro_llm/README.md) | o árbitro de blocos com modelo de linguagem: avaliado, com resultado negativo, e retirado do produto |
| [`../experiments/arbitro_llm/empacotamento.md`](../experiments/arbitro_llm/empacotamento.md) | como o modelo local seria empacotado e as medições que levaram a não integrá-lo |

Para **reproduzir as medições**: `python experiments/medicao/medir.py` e `python experiments/medicao/gold_real.py comparar` (detalhes e opções em [`medicao.md`](medicao.md)). Os PDFs reais e os corpora ficam fora do repositório (provas de terceiros).

## Sobre os nomes de etapas

O desenvolvimento foi organizado em etapas numeradas (4, 5, 6, 7A e 7B). Os nomes aparecem em alguns relatórios gerados em `experiments/medicao/` e no campo `origem` do `gold_blocos_reais.csv`, em que "etapa 6" marca os 6 primeiros casos (o primeiro lote). Não têm significado além da ordem cronológica.
