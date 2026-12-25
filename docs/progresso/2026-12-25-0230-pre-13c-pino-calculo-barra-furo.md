## 25/12/2026 — PRE.13c: cálculo do pino dos consolos, barra e furo na viga

- `concreto/pino_consolo.py`: força horizontal que o pino resiste (rótula plástica com a excentricidade da almofada) ou o atrito; aviso quando nenhum dos dois basta.
- Armadura do consolo: barra do pino em L na elevação, aberta, na tabela de ferros e no 3D da calculadora.
- Fôrma da viga: furo ø38 com bainha em planta, elevação, seção e nos detalhes «FUROS INICIAIS» e «FUROS FINAIS»; critério `pre_moldados_furo_pino`; avisos PRE-21 e PRE-22.
- Calculadora de consolo: grupo «Pino», desligado de início.
- Dúvida D-2976. Testes em `tests/test_pino_consolo_pre13c.py`; capturas `docs/capturas/pre-13c-*.png` (`tools/bench/capturar_pre13c.py`).
- Pendências: PRE.13b; ancoragem do pino no graute e fendilhamento da ponta da viga.
