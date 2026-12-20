# 20/12/2026 13h00 UTC — CB.2: textos da tabela de revisões nas colunas do template

Pedido do Eng. Rodrigo (20/12, 12h42 UTC, PDF da folha 001): «verifique os alinhamentos de texto no carimbo; a data da
revisão está desalinhada». Com o template do escritório, a data começava em 153,5 mm (coluna DATA da referência 004,
linha em 151) e a linha da coluna DATA do template fica em ~154,5 mm: a data passava por cima dela.

- `template_escritorio.colunas_das_revisoes`: as linhas verticais da faixa das revisões do template (inteiras ou em
  pedaços); `carimbo.desenhar_escritorio` põe REV, DES. e DATA centrados na célula do template (largura real da
  Romans, 1,2 mm das linhas, encolhe se não couber) e a descrição 3 mm depois da linha. Sem o template, como antes.
- Testes: tests/test_carimbo_revisoes_alinhadas_20_12.py; carimbo e template verdes.
- Captura: docs/capturas/cb-2-revisoes-alinhadas.png (template sintético; tools/bench/captura_revisoes_carimbo.py).
- Pendente: ok visual com o template real (fica fora do repositório).
