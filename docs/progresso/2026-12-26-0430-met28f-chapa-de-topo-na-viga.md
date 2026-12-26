## 26/12/2026 — MET.28f: chapa de topo em viga com viga na calculadora de ligações

- Calculadora «Ligação metálica»: a «Chapa de topo» aceita a viga de apoio, com uma viga ou uma de cada lado. As medidas do recorte e da chapa saem sugeridas (D-3670).
- A viga recortada entra nos elementos finitos sem as mesas no trecho do recorte: a resistência dela, que a D-3337 deixava em aberto, passa a ser verificada, com a flambagem da alma.
- «Importar ligações», «Ajustar até passar», ligações do projeto e detalhe em DXF seguem o mesmo caminho. Nas ligações do projeto, a chapa simples continua como o primeiro tipo sugerido.
- Detalhe: com vigas dos dois lados, a letra do corte B não cai mais sobre o título da elevação.
- Macros: junção da MET.28e com a TK.5f. O parâmetro `entre_mesas` da TK.5f virou `dentro`, o nome da MET.28c.
- Revisão independente: corrigidos o filete por fora da mesa sem lugar na chapa, o momento no caso de exemplo e a chapa com uma fila só.
- Testes com conta à mão em `tests/test_chapa_de_topo_na_viga_met28f.py`; capturas por `tools/bench/capturar_met28f.py`.
- Pendências: comparar um caso com o CYPE Connect; levar o raio do canto do recorte ao 3D, com o #2469; filas não alinhadas para vigas de alturas muito diferentes nos dois lados.
- Junção de 26/12 com a versão nova da TK.5f (#2475), a pilha dos joelhos (#2563) e a main: a cantoneira de ligação ganha a marca fixa da AS.2, com o prefixo num
  critério próprio (`metalicas_prefixo_cantoneira`, CL), e a barra que as ligações cortam vai e volta do Tekla com a posição da MET.32.
