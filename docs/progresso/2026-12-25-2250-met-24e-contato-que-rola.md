## 25/12/2026 — MET.24e: ponto de contato que anda para a alma no enrugamento

No colapso por elementos finitos do perfil dobrado, a força que entra pela mesa ficava parada no fim da dobra. Agora a dobra rola na chapa como um círculo: com o giro θ, o contato anda r·sen θ para a
alma e a excentricidade diminui. Vale no apoio e na carga concentrada, enquanto a força empurra a mesa contra a chapa (`Rolagem` em `estructo/aco/perfil_mef.py`).

Resultado no Ue 200 × 75 × 20, contra o Anexo D da NBR 14762 (razão antes e depois):

| Chapa | Carga no vão | Reação no apoio |
|---|---|---|
| 1,5 mm | 0,80 e 0,87 | 0,82 e 0,86 |
| 2,0 mm | 0,71 e 0,76 | 0,85 e 0,91 |
| 3,0 mm | 0,59 e 0,62 | 0,81 e 0,88 |

O que ainda falta para o Anexo D está na D-3191. Continua a favor da segurança. Muda só o colapso do perfil dobrado com comprimento de apoio; nenhuma tela muda.

Testes: `tests/test_aco_perfil_mef.py` (o contato conferido à mão). Roteiro: `tools/bench/enrugamento_met24.py`.
