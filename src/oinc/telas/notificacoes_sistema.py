import sqlite3
import zlib
from datetime import date

import flet as ft

from oinc import preferencias
from oinc.servicos.avisos import avisos, lembretes, lidos

COR = "#D9577A"


def numero(chave: str) -> int:
    return zlib.crc32(chave.encode()) & 0x7FFFFFFF


class NotificacoesSistema:
    def __init__(self, page: ft.Page, con: sqlite3.Connection, ao_tocar):
        import flet_notifications as ftn

        self.ftn = ftn
        self.page = page
        self.con = con
        self.ocupado = False
        self.servico = ftn.Notifications(
            android_default_icon="ic_stat_oinc",
            on_tap=lambda e: ao_tocar(e.payload),
        )
        canal = ftn.NotificationChannel(
            id="lembretes",
            name="Lembretes de contas",
            description="Contas fixas e faturas perto do vencimento",
            importance=ftn.AndroidImportance.HIGH,
        )
        self.opcoes = ftn.NotificationOptions(android=ftn.AndroidOptions(channel=canal, color=COR, auto_cancel=True))

    async def preparar(self) -> None:
        if self.ocupado:
            return
        self.ocupado = True
        try:
            if not preferencias.ler().get("notificacoes_pedidas"):
                await self.servico.request_permissions()
                preferencias.salvar("notificacoes_pedidas", True)
            await self.agendar()
            await self.mostrar_urgentes()
        except Exception:
            pass
        finally:
            self.ocupado = False

    async def agendar(self) -> None:
        await self.servico.cancel_all_pending()
        for lembrete in lembretes(self.con)[:40]:
            await self.servico.schedule(
                numero(lembrete.chave),
                when=lembrete.quando,
                title=lembrete.titulo,
                body=lembrete.texto,
                payload=lembrete.chave.rsplit(":", 1)[0],
                options=self.opcoes,
            )

    async def mostrar_urgentes(self) -> None:
        hoje = date.today().isoformat()
        mostradas = preferencias.ler().get("notificacoes_mostradas") or {}
        marcados = lidos()
        for aviso in avisos(self.con):
            if not aviso.urgente or aviso.chave in marcados or mostradas.get(aviso.chave) == hoje:
                continue
            await self.servico.show(numero(aviso.chave), title=aviso.titulo, body=aviso.texto, payload=aviso.chave, options=self.opcoes)
            mostradas[aviso.chave] = hoje
        preferencias.salvar("notificacoes_mostradas", {k: v for k, v in mostradas.items() if v == hoje})

    def ao_mudar_estado(self, e) -> None:
        if e.state in (ft.AppLifecycleState.HIDE, ft.AppLifecycleState.PAUSE):
            self.page.run_task(self.agendar_em_silencio)

    async def agendar_em_silencio(self) -> None:
        try:
            await self.agendar()
        except Exception:
            pass
