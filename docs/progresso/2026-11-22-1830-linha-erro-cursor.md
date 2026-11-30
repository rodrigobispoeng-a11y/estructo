## 22/11/2026 — Linha do erro presa ao cursor

Pedido do Eng. Rodrigo (22/11, 18h17 e 18h19 Cuiabá): «ao mostrar o erro na planta, crie uma linha com a origem
apontando o erro na planta»; «a linha fica com origem na posição do erro e a extremidade presa junto ao cursor».

O que mudou: dois cliques num erro da Central de avisos ou das Ocorrências levam à planta (como antes) e ligam uma linha
tracejada vermelha com origem no lugar do erro (o marcador do elemento; sem marcador, o centro do desenho dele) e a
ponta no cursor, acompanhando o mouse. A linha sobrevive ao redesenho e some no próximo clique ou no Esc
(`planta/vista.py`: `apontar_erro`, `ponto_do_erro`, `soltar_erro`; janela principal: `_apontar_erro`).

Testes: `tests/test_marcadores_consistencia.py::test_linha_do_erro_presa_ao_cursor`.

30/11/2026: conflito com a main resolvido. A linha elástica do erro já entrou na main pela consistência (#579, 23/11); deste PR fica só o aviso da Central com ponto ligando a mesma linha (`ir_para_aviso`), com teste em `tests/test_consistencia_linha_elastica_23_11.py`.
