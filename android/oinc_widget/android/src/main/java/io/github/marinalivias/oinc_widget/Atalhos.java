package io.github.marinalivias.oinc_widget;

import android.app.PendingIntent;
import android.content.Context;
import android.content.Intent;
import android.net.Uri;

final class Atalhos {
    static final String NOVO_GASTO = "oinc://app/novo";

    private Atalhos() {}

    static Intent abrirNovoGasto(Context contexto) {
        Intent intencao = new Intent(Intent.ACTION_VIEW, Uri.parse(NOVO_GASTO));
        intencao.setPackage(contexto.getPackageName());
        intencao.addFlags(Intent.FLAG_ACTIVITY_NEW_TASK | Intent.FLAG_ACTIVITY_SINGLE_TOP);
        return intencao;
    }

    static PendingIntent pendente(Context contexto) {
        return PendingIntent.getActivity(
            contexto,
            0,
            abrirNovoGasto(contexto),
            PendingIntent.FLAG_IMMUTABLE | PendingIntent.FLAG_UPDATE_CURRENT
        );
    }
}
