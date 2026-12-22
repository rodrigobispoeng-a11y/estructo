## 17/12/2026 — LE.1b: as cotas do «Gerar detalhamento» continuam automáticas

Achado do LE.1 (thread «Corrigir limpeza completa do edifício», #1764). Regra do Eng. Rodrigo (16/12/2026): cota
automática só sai à mão ou ao cotar automaticamente de novo.

**Causa:** o Gerar põe a cotagem da planta sem cotas (`gerar_folhas._cotar_planta`, EO.3) dentro da diferença
«Gerar detalhamento». No `Historico.executar`, `cotagem_automatica.completar_diferenca` tratava toda cota com chave
criada fora do «Cotar automaticamente» como cópia do usuário e tirava a chave (`cota_auto`). O «Cotar
automaticamente» seguinte via cotas comuns e punha as automáticas de novo por cima.

**O que mudou:** a cota criada com chave numa planta cujo registro de cotagem (`CotagemPlanta`) nasce na mesma
diferença é da cotagem, não cópia; fica com a chave. Cópia em planta que já tinha registro continua cota comum.

**Testes:** `tests/test_cotas_gerar_mantem_auto.py` (falhava antes da correção; cotar de novo dá diferença vazia,
desfazer/refazer mantém as chaves; cópia dentro de diferença do Gerar continua comum). Arquivos que tocam
`cota_auto`/`completar_diferenca`/Gerar: 130 testes passam.

**Pendência:** plantas já geradas antes desta correção ficam com as cotas comuns; o «Cotar automaticamente» nelas
põe as automáticas por cima (apagar as antigas à mão, ou limpar e gerar de novo).
