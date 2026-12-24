## 24/12/2026 — PG.77: peso, área e bloco comprimido da sapata no núcleo em Rust

- **O que mudou:** no motor das sapatas (`sapatacalc`), o peso variável em retângulo e em polígono, a área da seção e o bloco
  comprimido do momento são feitos no núcleo. A referência em Python continua e responde quando a entrada não é a esperada.
- **Medida por conta, na nuvem:** área da seção 90 → 28 µs, peso em retângulo 244 → 104, em polígono 1.709 → 501, armadura 681 → 185.
  O global inteiro com sapatas não foi medido à parte.
- **Testes:** `test_sapata_rust_pg77.py`, bit a bit contra a referência, também no job do núcleo (Linux e Windows).
- **Revisão independente:** aprovada, sem diferenças; dela veio o contorno que não se lê ficar com a referência.
