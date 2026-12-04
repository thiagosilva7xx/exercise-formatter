# Sanidade da cadeia com o llama-server real

Gerado por `tools/validar_cadeia_llm.py`. Servidor: wsl.exe -d Ubuntu-22.04 -- /home/USUARIO/provarq-llm/llama.cpp/build/bin/llama-server -m {modelo_wsl} --host 127.0.0.1 --port {porta} -c {contexto} -t {threads} --parallel 1 --no-webui. Modelo: `<DADOS>/modelos/qwen15-Q4_K_M.gguf`. Os 20 prompts de `prompts_referencia.json` (formato v1, sem layout), cada um com a sua gramática, temperatura 0, `cache_prompt: false`, `seed: 1`, `n_predict: 12`; 5 passadas.

| threads | acertos (1ª passada) | respostas iguais nas outras passadas | subida do servidor (s) | 1ª decisão (s) | média (s) | mediana (s) | p95 (s) | confiança média dos acertos | dos erros |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| 12 | 18 de 20 | 80 de 80 | 10.5 | 1.28 | 1.36 | 1.30 | 2.10 | 0.9894 | 0.6171 |
| 6 | 18 de 20 | 80 de 80 | 11.9 | 1.44 | 1.49 | 1.50 | 1.95 | 0.9894 | 0.6171 |

Erros da 1ª passada (id, esperado, resposta):

- 778: answer_key_subheading -> answer_key_heading
- 376: section_title -> header

**DEFEITO NA CADEIA: menos de 19 de 20.** Não se mede mais nada antes de achar o defeito (formato, gramática, template de chat).
