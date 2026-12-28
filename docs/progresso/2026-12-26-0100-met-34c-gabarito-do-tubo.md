## 26/12/2026 — MET.34c: gabarito da ponta do tubo em tamanho real

Continuação da MET.34b, sobre o #2473.

- **Gabarito:** a ponta do tubo aberta no papel, 1:1, para recortar, enrolar no tubo e riscar o corte. Vale para a boca de lobo e para o corte inclinado,
  no tubo redondo (uma peça só) e no retangular (uma faixa por face). Traz as geratrizes de cima, da frente e de trás e a cota para conferir a impressão (D-3464).
- **DXF:** «Exportar para CNC» grava em `DXF gabaritos` e mostra a curva na janela. A peça sem comprimento de fabricação passa a sair só com o gabarito.
- **Prancha:** grupo novo em «Gerar detalhamento», desmarcado até se pedir.

**Testes:** `tests/test_gabarito_tubo_met34c.py`: sela à mão e o papel enrolado no espaço caindo no cilindro do outro tubo, nos dois sentidos da peça.

- VALIDADO por Eng. Rodrigo em 26/12/2026 (04h43, Cuiabá): ok visual nas três capturas `docs/capturas/MET.34c-*.png`.

**Pendências:** MET.34d, boca de lobo na viga do pavimento em tubo e gabarito do tubo de conjunto soldado.
