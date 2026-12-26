## 15/12/2026 — VI.11s negativo de cada lado do apoio no eixo efetivo (D-2313)

- Vigas: com o critério `vigas_negativo_por_lado` (padrão sim, escolha do Eng. Rodrigo no cartão de 15/12), cada lado
  do apoio é dimensionado com o Md do seu eixo efetivo, como o RELGER do TQS (`ResultadoViga.flexao_lados`); o apoio
  fica com o maior lado. O comparador põe cada lado do RELGER contra o mesmo lado do Estructo.
- Placar 24 da obra-padrão: vigas, flexão 251 → 260 de 280.
- Pendência: comprimento das barras por lado (decalagem pelo As de cada lado).
