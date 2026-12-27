## 26/12/2026 — MET.22b10 Rasgos dos tubos no 3D, no IFC e no CNC

- A ligação passou a guardar os rasgos do tubo (`LigacaoMetalica.rasgos`, um por parede). A folha dos conjuntos, o 3D, o IFC e o CNC leem o mesmo dado; a nota da MET.22b9 deixou de medir a chapa por conta própria.
- 3D e IFC: o tubo com chapa de nó soldada aparece aberto na ponta e rasgado (`geometria/tubo_rasgado.py`, malha fechada). Só nas ligações lançadas no modelo.
- CNC: o tubo redondo sai no desenvolvimento, com os rasgos das pontas no contorno e os do meio como contornos internos; o retangular, face por face. O que não cabe não sai, com o motivo na lista.
- O tubo quadrado ou retangular dos critérios nunca saía no arquivo («a seção não é a do perfil»), porque o corpo dele é fechado: corrigido.
- O rasgo passante cresceu de 131 para 135 mm no galpão de exemplo: com o comprimento exato a chapa inclinada não entraria (D-3750). Por isso mudaram as medidas esperadas no teste da MET.22b9, com a conta refeita à mão nele.
- Marcas: tubos com rasgos diferentes têm marcas diferentes; o girado em torno do eixo ou lido da outra ponta continua a mesma marca.

Testes: `tests/test_rasgos_do_tubo_met22b10.py` e os vizinhos da metálica (MET.20 a MET.29 e MET.31, arquivo e IFC). A suíte completa fica para a fila.
Captura: `docs/capturas/met22b10-1-rasgos-no-3d.png`, por `tools/bench/capturar_met22b10.py`.

Pendências: conferir o zero e o sentido da volta numa máquina ou num arquivo do Tekla; o desenho da folha mostra os rasgos pelas notas, não pelo traço.
