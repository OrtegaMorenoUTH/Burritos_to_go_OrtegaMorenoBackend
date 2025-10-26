from django.contrib import admin
from django.core.exceptions import ValidationError
from django.contrib import messages
from django import forms
from .models import Pedido, Producto

class PedidoForm(forms.ModelForm):
    class Meta:
        model = Pedido
        fields = '__all__'

    def __init__(self, *args, **kwargs):
        self.request = kwargs.pop('request', None)
        super().__init__(*args, **kwargs)

    def clean(self):
        cleaned_data = super().clean()
        productos = cleaned_data.get('productos', [])
        cliente = cleaned_data.get('cliente')

        if not productos or not cliente:
            return cleaned_data  # Deja que otros validadores se encarguen

        total = sum(p.precio for p in productos)
        self._total_calculado = total  # Guardamos el total para usarlo en save()

        if cliente.saldo < total:
            raise ValidationError(f"❌ Saldo insuficiente. El cliente tiene ${cliente.saldo:.2f} y el pedido cuesta ${total:.2f}.")

        return cleaned_data
    
    def save(self, commit=True):
        instance = super().save(commit=False)
        instance.total = getattr(self, '_total_calculado', 0)

        if commit:
            instance.save()
            self.save_m2m()

            # ⚠ Solo aquí el pedido tiene PK garantizada
            cliente = instance.cliente
            cliente.saldo -= instance.total
            cliente.save()

            # Mensaje en la interfaz de admin
            if self.request:
                messages.success(
                    self.request,
                    f"✅ Pedido creado. Se descontaron ${instance.total:.2f} del saldo del cliente."
                )

        return instance

class PedidoAdmin(admin.ModelAdmin):
    form = PedidoForm
    exclude = ('total',)
    filter_horizontal = ('productos',)

    def save_model(self, request, obj, form, change):
        super().save_model(request, obj, form, change)

    def save_related(self, request, form, formsets, change):
        super().save_related(request, form, formsets, change)

        obj = form.instance

        total = sum(p.precio for p in obj.productos.all())
        obj.total = total
        obj.save(update_fields=['total'])

        cliente = obj.cliente
        cliente.saldo -= total
        cliente.save(update_fields=['saldo'])

        messages.success(
            request,
            f"✅ Pedido creado. Se descontaron ${total:.2f} del saldo del cliente {cliente.username}."
        )

admin.site.register(Pedido, PedidoAdmin)