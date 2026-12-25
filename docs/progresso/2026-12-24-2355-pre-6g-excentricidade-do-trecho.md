## 24/12/2026 — PRE.6g: excentricidade por trecho da viga no lugar da excentricidade da viga

- **Corrigido:** a excentricidade digitada num vão vale no lugar da excentricidade da viga, como no TQS. Antes o desenho, o 3D, a grelha e o pórtico somavam as duas, e o painel mostrava só a digitada.
- **Unir vigas:** a viga unida guarda a excentricidade de cada trecho pela regra nova; as faces continuam no lugar.
- **Obras a conferir:** nenhuma nos 76 modelos procurados. Nas obras com excentricidade por trecho, a da viga é zero, e o resultado não muda.
- **Testes:** `tests/test_excentricidade_do_trecho_d2927.py`, pela geometria: sólido, planta, grelha, pórtico e união.
- **Dúvida:** D-2927. Aberto: a ponte com o TQS não leva nem traz a excentricidade do trecho.
