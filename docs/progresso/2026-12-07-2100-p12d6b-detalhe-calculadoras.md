## 07/12/2026 — P.12d6b Detalhe DXF das calculadoras que não tinham desenho e o V-PRO

- Item: P.12d6b (pedido do Eng. Rodrigo de 07/12/2026: «para todas, adicione um botão para exportar o detalhe em
  dxf», «detalhe de armaduras e memorial de cálculo»). Hipóteses em D-1191.
- O que mudou (`estructo/aplicacoes/calculadoras_detalhe.py`, sem Qt; o detalhe sai pelos desenhos do modelo):
  - viga: o corte e a forma do estribo do detalhe das vigas (`viga_desenho._Viga.corte`, que ganhou `x_chamadas`
    para a seção T, e `chamada_estribo_linha`); mesa da seção T no contorno e na hachura;
  - pilar: `pilar_desenho.documento` de um lance montado com `armar_pilar` (retangular, circular, L e U);
  - seção oblíqua, chumbamento (seção + elevação com hef e ℓb) e protendida (feixe de cordoalhas no y do cabo e a
    passiva pelas áreas): seção genérica 1:25 (`_desenhar_secao`), com hachura sem furo pela fresta;
  - escada lisa: `escada_desenho.documento` com `escada_lisa.armar` e os parâmetros da rotina;
  - V-PRO: botões «Detalhe DXF» (o documento do «Detalhar viga», o do editor quando aberto) e «Memorial PDF» (dados,
    tabelas de Flexão, Cisalhamento e Protensão) na barra e no menu Arquivo.
  - `exportar_calculadora`: o motivo de «sem detalhe» (seção vazada, escada com patamar, Md = 0) vai para o aviso.
- Testes: `tests/test_calculadoras_detalhe_p12d6b.py` (22, oráculos à mão nos comprimentos e espaçamentos).
- Pendências: no pilar em L/U o desenho dos pilares (o mesmo do modelo) sobrepõe chamadas («C=153C/12») e o croqui
  do N2 encosta na cota: corrigir em `pilar_desenho`, que vale também para o modelo.
