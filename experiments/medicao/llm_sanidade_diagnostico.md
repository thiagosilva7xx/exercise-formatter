# Diagnóstico dos 2 erros da sanidade da cadeia (18 de 20 no Q4_K_M)

Feito com o servidor real (build 12207), os mesmos 20 prompts de referência, gramática por exemplo, temperatura 0, 12 threads. Probabilidades do 1º token: `top_logprobs`, antes da gramática.

| modelo | acertos | tokens do prompt (min / média / máx) | erros |
| --- | --- | --- | --- |
| Q4_K_M | 18 de 20 | 151 / 236 / 315 | id 778 (T29): esperado `answer_key_subheading`, resposta `answer_key_heading` (1º token `answer` 0,995; decide nos seguintes). id 376 (T32): esperado `section_title`, resposta `header` (`header` 0,636, `section` 0,296) |
| Q8_0 | 19 de 20 | 151 / 236 / 315 | id 376 (T32): `header` 0,817, `section` 0,145 |

Conclusão: o formato, a gramática e o template de chat estão certos (o número de tokens bate com o LEIA-ME, ~229; as respostas são estáveis); os erros são do modelo. O id 376 é o par crítico `section_title` x `header` que o LEIA-ME documenta e erra também no Q8_0; o id 778 é quantização (só o Q4_K_M erra).
