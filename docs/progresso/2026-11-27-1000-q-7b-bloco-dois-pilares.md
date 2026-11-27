## 27/11/2026 — Q.7b: bloco flexível sob vários pilares, do pórtico à emissão

## O que mudou
- Sólido mais rápido: o gradiente conjugado ganhou um pré-condicionador em dois níveis. O nível grosso usa os modos
  rígidos de agregados em caixas de 0,50 × 0,50 × 0,40 m (Vaněk, Mandel e Brezina, 1996). O VF-07 caiu de 4322 para
  316 iterações; com 8 pilares unitários, de mais de 30 min para 57 s. Nenhuma dependência nova: pyamg foi testado e
  não convergiu no VF-07.
- Caso novo `tests/test_blocos_flexivel_dois_pilares.py`: P1 e P2 a 1,80 m, vigas com 200 kN/m em dois pavimentos,
  bloco 3,70 × 1,90 × 0,60 com 6 estacas ø40, flexível pela D-211. Os oráculos são:
  - o equilíbrio vertical à mão;
  - a estática da parte além do corte x = 0,20, com as reações, o My, o Vx e as forças horizontais das estacas
    (tolerância 0,5 %).
  O caso vai do pórtico ao detalhe, à verificação e à emissão em DXF.
- Desenho: o corte de bloco com vários pilares passa a se referir ao centro dos pilares. Antes, o B-B ia para a
  coluna de estacas da ponta e a marca caía sobre o título PLANTA.

## Pendências
- D-650 (a) e (b) aguardam o Eng. Rodrigo.
- Q.7c: placa e grelha sobre molas × sólido; casos para outros programas.
