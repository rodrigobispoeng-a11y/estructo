## 05/12/2026 — IU.F10 visualizador de esforços reaproveita o pórtico

Monitoramento contínuo de travamentos (pedido do Eng. Rodrigo, 05/12/2026). Registro da vigia no notebook
(`%APPDATA%\EstructoCalc\Estructo\registro`): a pasta local roda a versão 0.1.1347, anterior às fatias IU.F6–IU.F9;
as travas dela foram medidas de novo na main com o edifício-modelo (`Edificio-exemplo-completo`, 05/12) e a vigia a
0,3 s. A maior que restou: abrir o visualizador de esforços resolvia o pórtico inteiro a cada abertura (49 s, com
andamento, e a interface parada 2,5 a 3,4 s seguidos pelo GIL da linha de cálculo).

- `pilares_do_modelo.portico_resolvido(extras=False)`: sem o pórtico enrijecido (D-996) e o VTN (D-1054), que o
  visualizador não usa (VTN: 6,7 s); a tupla é a mesma.
- `execucao_global.portico_para_consulta`: o pórtico guardado pela chave do conteúdo do modelo
  (`chave_do_portico`: hash das revisões do edifício, critérios, norma e demais dados do projeto; desenho e
  documentação fora, D-16); sem ele, as grelhas da transferência nos processos de trabalho, como no global (PG.16), e
  depois guardado (no máximo 2). O global guarda o pórtico que resolveu: depois dele o visualizador abre sem resolver.
- Medido (nuvem, 4 núcleos): 1.ª abertura 49 → 33,5 s; 2.ª abertura e depois do global 49 → 2,3 s; maior trava da
  interface na abertura 3,4 → 0,9 s. Snapshot igual (==), resultados e combinações iguais byte a byte no pickle.
- Teste: `tests/test_portico_consulta_iuf10.py` (oráculo: `portico_resolvido` completo no próprio teste).

Fila (HANDOFF «Interface fluida»): grelha do visualizador pela grelha do global; abrir projeto com import pesado
(scipy) na 1.ª abertura; recorte dos encontros no 3D; sonda do OptiX na linha da interface (Renderizar).
