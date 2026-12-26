## 25/12/2026 — AS.4a: dupla cantoneira e caixão lançados no edifício

- O catálogo ganhou as séries «Dupla cantoneira, chapa de 6,3/8/9,5/12,5 mm», «Caixão de dois U dobrados» e «Caixão de dois Ue dobrados», feitas dos
  perfis que já existiam. Aparecem no lançamento, nas propriedades, nas macros e no «Otimizar perfis». A dupla cantoneira só entra em barra.
- `perfis_metalicos.contornos` dá os corpos reais da seção (dois na dupla cantoneira). 3D, vistas, pranchas e IFC (`IfcCompositeProfileDef`) usam
  essa função. O CNC manda cada perfil solto, em dobro. O Tekla não tem perfil composto: a peça não vai, e o aviso diz o nome dela.
- Verificação pela NBR 8800:2024 (dupla) e pela NBR 14762:2010 (caixão), as mesmas contas da calculadora. Junto do resultado sai quantas chapas
  espaçadoras ou que espaçamento de solda a conta supõe (D-3501). Flexão no plano das mesas: D-3502.
- `criticos_catalogo.py` refeito com os 202 caixões; os 202 perfis de antes saíram iguais.
- Corrigido também: o corte dos tubos nas pranchas saía cheio, e o tubo detalhado pelos critérios não saía no CNC.
- Testes: `tests/test_perfis_compostos_as4a.py`, com Steiner e estática à mão e a calculadora como segundo caminho.
- Pendências: ligações da dupla cantoneira e espaçadoras como peças (AS.4d).

VALIDADO por Eng. Rodrigo em 25/12/2026, 20h03 (Cuiabá): telas e folha aprovadas no cartão do PR 2461.
