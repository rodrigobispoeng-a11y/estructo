## 25/12/2026 — MET.20c2: barras de aço em qualquer posição no pórtico

- Viga de cobertura, terça, contraventamento, montante e tirante entram no pórtico, ligados aos pilares, às vigas e entre si (D-3074).
- Peso próprio pelo perfil e carga permanente e variável por metro, no painel de propriedades; contam também no somatório de cargas.
- O visualizador de esforços mostra a cobertura acima do último pavimento e lista as barras por função.
- O aviso ACO-04, de barra fora do pórtico, saiu.
- Testes com estática à mão (travessa biarticulada, arco de três rótulas, montante no meio da viga, somas de reações):
  `tests/test_barras_no_portico_met20c2.py`. Falta comparar com outro programa e verificar os perfis (MET.21).
