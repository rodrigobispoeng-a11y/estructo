## 26/12/2026 — AUD: três diferenças no envio das ligações ao Tekla

Leitura linha a linha de `estructo/tekla` (22 arquivos). Só Python da ponte; o C# não mudou.

- **Recorte da mesa ou da alma em barra girada de 180°:** o recorte ia para o lado contrário da seção, e o do U em pé também. O sentido
  passa a sair da forma do perfil, como na altura que `enviar.altura_no_tekla` manda, e não do eixo da barra.
- **Parafuso trocado por um de diâmetro vizinho no Tekla** (3/4" por M20, por exemplo): a troca ficava dentro da tolerância das medidas e
  não aparecia. Agora o diâmetro e a norma são comparados exatos.
- **Gancho do chumbador:** ia com raio de 2 diâmetros no eixo. Passa a ir com o do pino da NBR 6118 (9.4.2.3), o mesmo do 3D, do corte e
  da ancoragem (`raio_do_gancho`): 3 diâmetros no aço liso a partir de 20 mm. A ponta reta continua com 2 diâmetros.

Reenviar ao Tekla: ligação com recorte em barra girada de 180° ou em U, e placa de base com chumbador de gancho.

Testes: `tests/test_tekla_ligacoes.py` (posição do recorte nas quatro montagens, troca de 3/4" por M20 e as medidas do gancho pela norma) e
todos os da ponte. A rodada no Tekla não foi feita.
