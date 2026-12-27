## 27/12/2026 — MET.25q: chapa de topo soldada na alma do pilar

- A macro «Chapa de topo» ganha a opção «No apoio: Soldada»: a chapa vai no pilar ou na viga de apoio com filete em volta, sem furos nem parafusos. O padrão continua «Parafusada».
- A aba «Soldas» confere, na solda dessa chapa com a alma do pilar: a alma à flexão e à punção, o enrijecedor por trás, a chapa à flexão entre a mesa que puxa e os filetes, e os filetes junto
  dessa mesa com a força inteira dela (D-4005). Antes só a solda por igual se conferia, e o nó saía «Atende» com a alma fraca.
- Na solda da viga com a chapa, a mesa só conta inteira se a chapa e a alma juntas a seguram.

Testes: `tests/test_chapa_soldada_na_alma_met25q.py`, com as contas à mão. Capturas: `tools/bench/capturar_met25q.py`.

Pendências: a parede do pilar de tubo; a chapa soldada na mesa do pilar à flexão.
