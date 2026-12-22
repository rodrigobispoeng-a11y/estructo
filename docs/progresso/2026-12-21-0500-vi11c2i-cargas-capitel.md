## 21/12/2026 — VI.11c2i: cargas da nervurada com capitéis fixas por seção, como o TQS (D-2417)

- Item: fila da frente A (obra-padrão × TQS), geometria Piso 1: carga da grelha na laje lisa com capitéis e ΣFZ do PP.
- O que mudou: critério `grelha_cargas_nervurada_capitel_tqs` (padrão sim): com capitéis, as regras de carga por seção
  da nervurada (D-2355, D-2358) também valem; a barra do capitel leva a metade da largura das barras internas da
  direção dela (γ·h·w no PP, p·w nos outros casos), e o resto fica uniforme nas faixas e células.
- Placar (geometria): barras com carga ≠ .GRE 2216 → 392; ΣFZ do PP dentro da tolerância; esforços na apertada
  661 → 675 (dentro de 5 %: 719 → 718); reações 124 → 120/124 (V1 R P3 10 %).
- Pendências: repartição do resto entre faixas e células; V1 R P3; P7 eixo menor; P8 lance 1.
