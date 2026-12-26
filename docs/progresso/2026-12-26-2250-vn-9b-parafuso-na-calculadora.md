## 26/12/2026 — VN.9b, a força do vento por parafuso da telha na calculadora de vento

- Seção «Telha e parafusos» na entrada: telha, parafusos por telha, vãos, balanço, longarinas, mesa e fu do apoio, tração do parafuso, ensaio da telha termoacústica e fator do vento.
- Na aba «Telhas e fixações», em cada faixa de sucção: a força no parafuso, o aproveitamento e quantos parafusos bastam. Em cima, o resultado, a resistência que manda e o que falta informar.
- Só nos galpões, telhados múltiplos, coberturas isoladas e marquise. O arquivo gravado antes abre com a telha de partida.
- `aco/parafuso_telha.py` e `modelo/produtos_fechamento.py` são os mesmos da pilha da telha (VN.9a): este item entra depois dela.
- Hipóteses: D-4093. Testes: `tests/test_calculadora_vento_parafusos_vn9b.py`. Capturas: `tools/bench/capturar_vn9.py`.

Revisão independente (26/12/2026): reprovou a primeira versão, corrigida com teste. A cobertura isolada com obstrução e a marquise só tinham a sucção local de −2,0; agora têm também a das bordas da
edificação fechada com cpi = +0,8. «Ler do edifício» apagava a telha digitada, a termoacústica sem ensaio dizia quantos parafusos bastam, e o catálogo em kgf não cabia no campo.
