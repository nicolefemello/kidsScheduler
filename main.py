#!/usr/bin/env python3
"""Ponto de entrada do Gerador de Escalas do Ministério Infantil BNTC."""

from __future__ import annotations

import sys
import unicodedata
from datetime import date
from pathlib import Path

from kidsScheduler.modules.exporter import exportar_csv, exportar_json, imprimir_escala
from kidsScheduler.modules.loader import (
    carregar_historico,
    carregar_voluntarios,
    ids_bloqueados_no_primeiro_domingo,
)
from kidsScheduler.modules.scheduler import EscalaImpossivelError, domingos_do_mes, gerar_escala_mes
from kidsScheduler.modules.validator import validar_escala

PASTA_BASE = Path(__file__).resolve().parent
ARQUIVO_VOLUNTARIOS = PASTA_BASE / "voluntarios.json"
PASTA_ESCALAS = PASTA_BASE / "escalas"


def normalizar(texto: str) -> str:
    forma = unicodedata.normalize("NFKD", texto)
    sem_acentos = "".join(c for c in forma if not unicodedata.combining(c))
    return sem_acentos.strip().casefold()


def perguntar_mes_ano() -> tuple[int, int]:
    while True:
        entrada = input("Informe o mês e ano da escala (MM/AAAA): ").strip()
        try:
            mes_texto, ano_texto = entrada.split("/")
            mes, ano = int(mes_texto), int(ano_texto)
            if 1 <= mes <= 12 and ano >= 2000:
                return ano, mes
        except (ValueError, TypeError):
            pass
        print("Entrada inválida. Exemplo: 12/2026.\n")


def perguntar_domingos_sem_espaco_kids(
    domingos: list[tuple[int, date]],
) -> set[int]:
    print("\nDOMINGOS DO MÊS")
    for posicao, data_domingo in domingos:
        print(f"  {posicao}º domingo — {data_domingo:%d/%m/%Y}")

    validas = {posicao for posicao, _ in domingos}
    while True:
        entrada = input(
            "\nQuais domingos NÃO terão Espaço Kids? Informe as posições separadas por vírgula "
            "(Enter para nenhum): "
        ).strip()
        if not entrada:
            return set()

        excluidos: set[int] = set()
        invalida = False
        for parte in entrada.split(","):
            parte = parte.strip()
            if not parte.isdigit() or int(parte) not in validas:
                print(f"Domingo inválido: {parte!r}. Use apenas as posições listadas.")
                invalida = True
            else:
                excluidos.add(int(parte))
        if not invalida:
            return excluidos


def perguntar_cultos_por_domingo(
    domingos: list[tuple[int, date]],
) -> dict[int, int]:
    """Registra quantos cultos acontecem; a mesma equipe atende todos eles."""
    resultado: dict[int, int] = {}
    print("\nQUANTIDADE DE CULTOS")
    print("A mesma equipe será escalada para todos os cultos daquele domingo.")

    for posicao, data_domingo in domingos:
        while True:
            entrada = input(
                f"{posicao}º domingo ({data_domingo:%d/%m/%Y}) — quantos cultos haverá? [1]: "
            ).strip()
            if not entrada:
                resultado[posicao] = 1
                break
            try:
                quantidade = int(entrada)
                if quantidade >= 1:
                    resultado[posicao] = quantidade
                    break
            except ValueError:
                pass
            print("Informe um número inteiro maior ou igual a 1.")

    return resultado


def resolver_voluntarios(entrada: str, voluntarios) -> set[int]:
    por_id = {v.id: v for v in voluntarios}
    por_nome: dict[str, list] = {}
    for voluntario in voluntarios:
        por_nome.setdefault(normalizar(voluntario.nome), []).append(voluntario)

    ids: set[int] = set()
    for parte in entrada.split(","):
        parte = parte.strip()
        if not parte:
            continue

        if parte.isdigit() and int(parte) in por_id:
            ids.add(int(parte))
            continue

        chave = normalizar(parte)
        correspondencias = por_nome.get(chave, [])
        if not correspondencias:
            correspondencias = [
                voluntario
                for nome_normalizado, pessoas in por_nome.items()
                if chave and chave in nome_normalizado
                for voluntario in pessoas
            ]

        if len(correspondencias) == 1:
            ids.add(correspondencias[0].id)
        elif len(correspondencias) > 1:
            nomes = ", ".join(sorted({v.nome for v in correspondencias}))
            print(f"[AVISO] '{parte}' corresponde a mais de uma pessoa ({nomes}); não foi incluído.")
        else:
            print(f"[AVISO] Voluntário não encontrado: {parte!r}.")

    return ids


def perguntar_indisponibilidades(
    domingos: list[tuple[int, date]], voluntarios
) -> dict[int, set[int]]:
    resultado: dict[int, set[int]] = {}
    print("\nINDISPONIBILIDADES")
    print("Informe nomes ou IDs separados por vírgula. Enter significa todos disponíveis.")

    for posicao, data_domingo in domingos:
        entrada = input(
            f"{posicao}º domingo ({data_domingo:%d/%m/%Y}) — indisponíveis: "
        ).strip()
        resultado[posicao] = resolver_voluntarios(entrada, voluntarios) if entrada else set()

    return resultado


def perguntar_seed() -> int | None:
    entrada = input("\nSeed para reproduzir o sorteio (Enter para aleatório): ").strip()
    if not entrada:
        return None
    try:
        return int(entrada)
    except ValueError:
        print("[AVISO] Seed inválida; será utilizado sorteio aleatório.")
        return None


def confirmar_sobrescrita(caminho_csv: Path, caminho_json: Path) -> bool:
    existentes = [str(p.name) for p in (caminho_csv, caminho_json) if p.exists()]
    if not existentes:
        return True
    print("\nJá existem arquivos desta competência:")
    for nome in existentes:
        print(f"  - {nome}")
    resposta = input("Deseja substituí-los? (s/N): ").strip().casefold()
    return resposta in {"s", "sim"}


def main() -> int:
    print("=" * 76)
    print("GERADOR DE ESCALA — MINISTÉRIO INFANTIL BNTC")
    print("=" * 76)

    try:
        voluntarios = carregar_voluntarios(ARQUIVO_VOLUNTARIOS)
    except (FileNotFoundError, OSError, ValueError) as exc:
        print(f"\n[ERRO] Não foi possível carregar voluntarios.json: {exc}")
        return 1

    ativos = [v for v in voluntarios if v.ativo and not v.is_lider]
    lideres = [v for v in voluntarios if v.is_lider]
    inativos = [v for v in voluntarios if not v.ativo]
    print(f"\nCadastros: {len(voluntarios)}")
    print(f"Voluntários ativos elegíveis: {len(ativos)}")
    print(f"Líderes excluídos da escala: {len(lideres)}")
    print(f"Inativos excluídos da escala: {len(inativos)}")

    ano, mes = perguntar_mes_ano()
    todos_domingos = domingos_do_mes(ano, mes)
    excluidos = perguntar_domingos_sem_espaco_kids(todos_domingos)
    domingos = [(pos, data) for pos, data in todos_domingos if pos not in excluidos]

    if not domingos:
        print("\n[AVISO] Nenhum domingo terá Espaço Kids. Nenhuma escala foi gerada.")
        return 0

    cultos = perguntar_cultos_por_domingo(domingos)
    indisponibilidades = perguntar_indisponibilidades(domingos, voluntarios)
    seed = perguntar_seed()

    try:
        historico = carregar_historico(PASTA_ESCALAS)
    except (OSError, ValueError) as exc:
        print(f"\n[ERRO] O histórico precisa ser corrigido antes de gerar uma nova escala: {exc}")
        return 1

    bloqueados_primeiro_domingo = ids_bloqueados_no_primeiro_domingo(historico, ano, mes)

    print("\nGerando escala mensal...\n")
    try:
        escala = gerar_escala_mes(
            ano=ano,
            mes=mes,
            domingos=domingos,
            cultos_por_domingo=cultos,
            voluntarios=voluntarios,
            indisponibilidades=indisponibilidades,
            ids_bloqueados_primeiro_domingo=bloqueados_primeiro_domingo,
            seed=seed,
        )
    except EscalaImpossivelError as exc:
        print(f"\n[ESCALA NÃO GERADA]\n{exc}")
        return 1

    erros = validar_escala(
        escala,
        indisponibilidades,
        bloqueados_primeiro_domingo,
    )
    if erros:
        print("\n[ERRO] A escala não passou na validação final. Nenhum arquivo foi salvo:")
        for erro in erros:
            print(f"  - {erro}")
        return 1

    imprimir_escala(escala)

    PASTA_ESCALAS.mkdir(parents=True, exist_ok=True)
    caminho_csv = PASTA_ESCALAS / f"escala_{ano}_{mes:02d}.csv"
    caminho_json = PASTA_ESCALAS / f"escala_{ano}_{mes:02d}.json"

    if not confirmar_sobrescrita(caminho_csv, caminho_json):
        print("\nOperação cancelada. Os arquivos existentes foram mantidos.")
        return 0

    exportar_csv(escala, caminho_csv)
    exportar_json(escala, caminho_json)

    print("\n[SUCESSO] Escala validada e salva:")
    print(f"  CSV:  {caminho_csv}")
    print(f"  JSON: {caminho_json}")
    print("  O histórico CSV será utilizado nas próximas gerações.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
