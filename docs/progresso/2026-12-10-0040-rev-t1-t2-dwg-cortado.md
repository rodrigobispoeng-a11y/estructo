## 10/12/2026 — Revisão T1+T2: DWG do TQS cortado não derruba a importação; leitor único do R10

Lote 1 da revisão do código (relatório de 10/12, itens T1 e T2), aprovado pelo Eng. Rodrigo em 10/12 04h13 UTC.

- `estructo/tqs/dwg_r10.py` (novo): o laço que percorre a seção de entidades do DWG R10 do TQS, antes copiado em
  `dwg_ferros.ler_dwg_tqs` e `formas_dwg.entidades_dwg` (o bit 0x80 da entidade própria foi corrigido duas vezes).
  Cada leitura é conferida contra o tamanho do arquivo; arquivo cortado ou fora do formato levanta `ErroDWGTQS`, o
  erro que `tqs/edificio_pasta.py` já captura para pular o desenho e seguir. Antes, um DWG cortado (cópia
  interrompida, OneDrive sincronizando) gerava `struct.error` e a importação da obra inteira parava.
- `ErroDWGTQS` e `ASSINATURA_R10` moram em `dwg_r10` e continuam importáveis de `dwg_ferros`.
- Ferro inteligente ilegível continua virando aviso, agora também se o erro for `struct.error`/`IndexError`.
- Sem mudança de resultado: os desenhos inteiros são lidos igual (testes de `tests/test_tqs*` passando).

Teste: `tests/test_tqs_dwg_r10_cortado.py` (arquivo sintético com linha, texto, polilinha, cotagem e dois ferros, um
com o prefixo 0x80): três cortes escolhidos à mão e depois TODOS os cortes do arquivo, com o fim da seção mantido ou
ajustado; os dois leitores leem ou levantam `ErroDWGTQS`, nunca outro erro. Falhava na main (`struct.error`).

Pendências: nenhuma.
