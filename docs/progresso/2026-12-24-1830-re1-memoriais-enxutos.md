## 24/12/2026 — RE.1: memoriais e relatórios mais enxutos, sem perder informação

Pedido do Eng. Rodrigo (24/12/2026): «simplificar os relatórios e memoriais, pra manter uma forma mais enxuta mas sem omitir informações
importantes. Os que foram copiados do TQS, pode manter como o TQS. Mantenha o layout já definido».

Edifício-exemplo, nível Intermediário (o padrão), medido com `tools/bench/medir_relatorios.py`: memorial 235 → 132 folhas; relatório completo
124 → 69. O nível Completo continua com todas as combinações, a memória corrida das lajes e cada aviso com o número dele.

O que mudou no Intermediário (`estructo/memoria_enxuta.py`, `desenho/memorial_pdf.py`):
- a mesma verificação em várias combinações sai na que governa (maior solicitante/resistente, ou a maior razão das comparações que o motor
  escreveu), com o número de combinações; das que não atendem, a pior com a conta e as outras com o nome e o aproveitamento. Sem número que
  ordene, todas ficam;
- seções seguidas com uma verificação só ficam numa tabela, com o número do item em cada linha (os números dos itens não mudam);
- critério de cálculo ou nota sem medida do elemento sai uma vez no documento e depois como «ver 4.2.6»; dados e medidas do elemento nunca saem;
- força cortante das vigas (e a torção) em tabela por vão; camadas das lajes em tabela; mínima adotada (já na tabela) e torção desprezada numa
  linha; lista de combinações em séries («ELU1 a ELU3»);
- passos que não atendem listados uma vez, na síntese; pendências iguais juntas; anexo com a mesma ocorrência numa linha.
Relatório completo (`relatorio_completo.enxugar`, `relatorio_pdf.exportar(seguidas=)`): elementos em sequência na folha, sem título solto; notas
iguais uma vez; memória corrida das lajes só no Completo; ocorrências por elemento. Título de colunas de duas linhas se repete na outra folha.

Corrigido junto: a conta das sapatas escrevia «VSd ≤ VRd1» com VSd maior quando a seção atendia com estribos; o sinal agora sai dos dois números.
Avisos das vigas e lajes em tf (vinham em kN·m com ponto decimal).

Não mudaram: páginas e listagens copiadas do TQS (pilares, resumo estrutural, relatório geral de vigas, plantas e materiais) e nenhum cálculo.

Testes: `tests/test_memorial_enxuto_re1.py` e os de memoriais e relatórios. Um teste de formato mudou (`test_conferencia_pilares_fr1a`: os pilares
da mesma ocorrência numa linha). Pendência: RE.2 (blocos, muros, cortinas e punção, depois dos PRs em andamento).
