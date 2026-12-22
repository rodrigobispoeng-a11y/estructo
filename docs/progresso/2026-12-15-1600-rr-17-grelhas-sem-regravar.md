## 15/12/2026 — RR.17 2º global igual não regrava as grelhas guardadas

Frente RR (thread «Cortar o tempo do processamento global (2)»).

- Ao fim de cada global a janela guarda em disco as grelhas dele (GD.9, `memoria_grelhas.guardar`), na linha da
  interface. Com a mesma chave (modelo, critérios e impressão do código iguais) o arquivo já existe e o conteúdo seria
  o mesmo: agora só a data do arquivo é renovada (a aparação tira os mais antigos), sem refazer o pickle.
- OBRA-7: refazer o pickle das 13 grelhas custava ~4,3 s na linha da interface a cada global; OBRA-3 0,5–0,8 s → 0,01 s.
- `tools/bench/global_assinatura.py` com `GUARDAR_GRELHAS=1` mede a gravação (1ª e 2ª vez, quantas grelhas e, se
  alguma não se deixa guardar, por quê).
- Teste: `tests/test_gd9_memoria_grelhas.py::test_segundo_global_igual_nao_regrava_as_grelhas` (falha sem a mudança).
