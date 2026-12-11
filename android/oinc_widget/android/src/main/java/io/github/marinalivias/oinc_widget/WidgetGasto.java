package io.github.marinalivias.oinc_widget;

import android.appwidget.AppWidgetManager;
import android.appwidget.AppWidgetProvider;
import android.content.Context;
import android.widget.RemoteViews;

public class WidgetGasto extends AppWidgetProvider {
    @Override
    public void onUpdate(Context contexto, AppWidgetManager gerenciador, int[] ids) {
        for (int id : ids) {
            RemoteViews vista = new RemoteViews(contexto.getPackageName(), R.layout.oinc_widget);
            vista.setOnClickPendingIntent(R.id.oinc_widget_raiz, Atalhos.pendente(contexto));
            gerenciador.updateAppWidget(id, vista);
        }
    }
}
