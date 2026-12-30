"""Exibição tabular no terminal e exportação para CSV/JSON."""

from __future__ import annotations

import csv
import json
import textwrap
from pathlib import Path

from .models import DomingoEscalado, Escala, Voluntario

MESES_PT = {
    1: "jan", 2: "fev", 3: "mar", 4: "abr", 5: "mai", 6: "jun",
    7: "jul", 8: "ago", 9: "set", 10: "out", 11: "nov", 12: "dez",
}


def _linhas_celula(texto: str, largura: int) -> list[str]:
    linhas: list[str] = []
    for parte in texto.split("\n"):
        if not parte:
            linhas.append("")
        else:
            linhas.extend(textwrap.wrap(parte, width=largura, break_long_words=True) or [""])
    return linhas or [""]


def _celula_green(dom: DomingoEscalado) -> str:
    green = dom.green
    linhas = [
        f"Piscina/porta: {green.porta.nome}",
        f"Brinquedos/casinhas: {green.brinquedos_casinhas.nome}",
        f"Escorregadores: {green.escorregadores.nome}",
        "Brinquedão: " + ", ".join(v.nome for v in green.brinquedao),
        "Apoio: " + (", ".join(v.nome for v in green.apoio) if green.apoio else "—"),
    ]
    return "\n".join(linhas)


def _celula_yellow(dom: DomingoEscalado) -> str:
    return "\n".join(
        [
            f"Responsável: {dom.yellow.responsavel.nome}",
            f"Auxiliar: {dom.yellow.auxiliar.nome}",
        ]
    )


def _celula_red(dom: DomingoEscalado) -> str:
    return dom.red.nome


def imprimir_escala(escala: Escala) -> None:
    """Imprime uma tabela semelhante ao quadro visual de referência."""
    titulo = f"ESCALA MINISTÉRIO INFANTIL BNTC - {MESES_PT[escala.mes]}/{escala.ano}"
    larguras = (12, 39, 30, 24)
    cabecalhos = ("DATA", "🟢 GREEN (2 a 4 anos)", "🟡 YELLOW (5 a 7 anos)", "🔴 RED (8 a 11 anos)")

    def formatar_linha(celulas: list[str]) -> list[str]:
        quebradas = [_linhas_celula(valor, largura) for valor, largura in zip(celulas, larguras)]
        altura = max(len(coluna) for coluna in quebradas)
        saida = []
        for indice in range(altura):
            partes = []
            for coluna, largura in zip(quebradas, larguras):
                valor = coluna[indice] if indice < len(coluna) else ""
                partes.append(" " + valor.center(largura) + " ")
            saida.append("│" + "│".join(partes) + "│")
        return saida

    largura_interna = sum(larguras) + 2 * len(larguras) + (len(larguras) - 1)
    largura_total = largura_interna + 2
    print("\n" + "═" * largura_total)
    print(titulo.center(largura_total))
    print("═" * largura_total)

    print("┌" + "┬".join("─" * (largura + 2) for largura in larguras) + "┐")
    print("│" + "│".join(" " + titulo_c.center(largura) + " " for titulo_c, largura in zip(cabecalhos, larguras)) + "│")
    print("├" + "┼".join("─" * (largura + 2) for largura in larguras) + "┤")

    for indice, dom in enumerate(escala.domingos):
        data_texto = f"{dom.data:%d/%m/%Y}\n{dom.cultos} culto(s)"
        celulas = [data_texto, _celula_green(dom), _celula_yellow(dom), _celula_red(dom)]
        for linha in formatar_linha(celulas):
            print(linha)
        complementar = (
            f"COMPLEMENTARES — Recepção: {dom.recepcao.nome} | "
            f"Plaquinha: {', '.join(v.nome for v in dom.plaquinha)}"
        )
        comp_linhas = textwrap.wrap(complementar, width=largura_interna - 4) or [""]
        for comp_linha in comp_linhas:
            print("│ " + comp_linha.ljust(largura_interna - 2) + " │")
        if dom.observacoes:
            for observacao in dom.observacoes:
                texto = f"Observação: {observacao}"
                for obs_linha in textwrap.wrap(texto, width=largura_interna - 4):
                    print("│ " + obs_linha.ljust(largura_interna - 2) + " │")
        if indice < len(escala.domingos) - 1:
            print("├" + "─" * largura_interna + "┤")

    print("└" + "┴".join("─" * (largura + 2) for largura in larguras) + "┘")
    print("\nObservação: a mesma equipe atende a todos os cultos registrados em cada domingo.")


def _registros_domingo(dom: DomingoEscalado):
    registros: list[tuple[Voluntario, str, str]] = [
        (dom.red, "red", "responsavel"),
        (dom.yellow.responsavel, "yellow", "responsavel"),
        (dom.yellow.auxiliar, "yellow", "auxiliar"),
        (dom.green.porta, "green", "piscina_porta"),
        (dom.green.brinquedos_casinhas, "green", "brinquedos_casinhas"),
        (dom.green.escorregadores, "green", "escorregadores"),
    ]
    registros.extend((v, "green", "brinquedao") for v in dom.green.brinquedao)
    registros.extend((v, "green", "apoio") for v in dom.green.apoio)
    return registros


def exportar_csv(escala: Escala, caminho: str | Path) -> None:
    caminho = Path(caminho)
    caminho.parent.mkdir(parents=True, exist_ok=True)

    with caminho.open("w", encoding="utf-8-sig", newline="") as arquivo:
        campos = [
            "data", "numero_domingo", "voluntario_id", "voluntario_nome",
            "setor", "funcao", "cultos", "recepcao_id", "recepcao_nome",
            "plaquinha_ids", "plaquinha_nomes",
        ]
        escritor = csv.DictWriter(arquivo, fieldnames=campos)
        escritor.writeheader()

        for dom in escala.domingos:
            ids_plaquinha = ";".join(str(v.id) for v in dom.plaquinha)
            nomes_plaquinha = ";".join(v.nome for v in dom.plaquinha)
            for voluntario, setor, funcao in _registros_domingo(dom):
                escritor.writerow(
                    {
                        "data": dom.data.isoformat(),
                        "numero_domingo": dom.numero_domingo,
                        "voluntario_id": voluntario.id,
                        "voluntario_nome": voluntario.nome,
                        "setor": setor,
                        "funcao": funcao,
                        "cultos": dom.cultos,
                        "recepcao_id": dom.recepcao.id,
                        "recepcao_nome": dom.recepcao.nome,
                        "plaquinha_ids": ids_plaquinha,
                        "plaquinha_nomes": nomes_plaquinha,
                    }
                )


def exportar_json(escala: Escala, caminho: str | Path) -> None:
    caminho = Path(caminho)
    caminho.parent.mkdir(parents=True, exist_ok=True)

    def pessoa(v: Voluntario) -> dict:
        return {"id": v.id, "name": v.nome}

    dados = {
        "ano": escala.ano,
        "mes": escala.mes,
        "domingos": [],
    }

    for dom in escala.domingos:
        dados["domingos"].append(
            {
                "data": dom.data.isoformat(),
                "numero_domingo": dom.numero_domingo,
                "cultos": dom.cultos,
                "equipe_compartilhada_entre_cultos": True,
                "salinhas": {
                    "green": {
                        "piscina_porta": pessoa(dom.green.porta),
                        "brinquedos_casinhas": pessoa(dom.green.brinquedos_casinhas),
                        "escorregadores": pessoa(dom.green.escorregadores),
                        "brinquedao": [pessoa(v) for v in dom.green.brinquedao],
                        "apoio": [pessoa(v) for v in dom.green.apoio],
                    },
                    "yellow": {
                        "responsavel": pessoa(dom.yellow.responsavel),
                        "auxiliar": pessoa(dom.yellow.auxiliar),
                    },
                    "red": pessoa(dom.red),
                },
                "complementares": {
                    "recepcao": pessoa(dom.recepcao),
                    "plaquinha": [pessoa(v) for v in dom.plaquinha],
                },
                "observacoes": dom.observacoes,
            }
        )

    with caminho.open("w", encoding="utf-8") as arquivo:
        json.dump(dados, arquivo, ensure_ascii=False, indent=2)
        arquivo.write("\n")
