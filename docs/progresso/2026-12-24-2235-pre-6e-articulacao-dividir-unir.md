## 24/12/2026 — PRE.6e: articulação e engaste no apoio certo ao dividir, unir e espelhar vigas

- **Dividir:** cada articulação de trecho e cada engaste parcial fica no apoio em que estava, também com o corte fora do centro do pilar; antes a viga inteira se repetia nas duas partes.
- **Unir:** as articulações das duas vigas passam para o eixo unido, em qualquer ordem e sentido; antes as da que sai se perdiam. O engaste parcial do encontro vira articulação de trecho com o mesmo fator.
- **Espelhar:** o engaste parcial troca de ponta com a viga, também nas exceções por ocorrência.
- **Grelha moldada no local:** a articulação informada em pilar com mais de 25 cm na direção da viga agora age (era ignorada). Muda só a obra que tem articulação ou engaste parcial informado num pilar assim.
- **Testes:** `tests/test_articulacao_dividir_unir_pre6e.py`, com a geometria e o momento f vezes o elástico à mão.
- **Dúvida:** D-2927 (adotada, como o TQS), com dois pontos abertos: o fator geral dos critérios no pilar largo, e o desnível final e as seções por trecho ao dividir, unir e espelhar.
