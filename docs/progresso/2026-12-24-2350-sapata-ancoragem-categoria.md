## 24/12/2026 — Ancoragem e arranque das sapatas pela categoria do aço (D-2431)

Achado ao revisar os memoriais (RE.3). Com o CA-50 lido em kgf/cm² (490,3 MPa, D-2430, ligado por padrão), o motor das sapatas não reconhecia a
categoria do aço: o η1 (9.3.2.1), o pino e a perna do gancho (Tabela 9.1) ficavam sem valor, e a ancoragem das armaduras, o arranque dos pilares
e a ancoragem da viga alavanca saíam «NÃO VERIFICADO» em toda sapata do processamento. Agora vão pela categoria, como nas vigas e nos pilares
(`materiais_6118.fyk_da_categoria`).

Edifício-exemplo: S4 a S8, a S2 e a VA1 passam a ATENDE nos dois itens. A S3 (associada) passa a NÃO ATENDE na ancoragem, falha que antes não
aparecia; ela já não atendia pela geometria. As armaduras calculadas não mudam.

Teste: `tests/test_sapata_ancoragem_categoria_d2431.py` (conta à mão). Sapatas que antes saíam só com a ressalva podem passar a NÃO ATENDE.
