from django.conf import settings
from django.contrib import messages
from django.core.cache import cache
from django.core.exceptions import PermissionDenied
from django.urls import reverse_lazy
from django.utils.decorators import method_decorator
from django.views.decorators.cache import cache_page
from django.views.generic import CreateView
from django.views.generic import DeleteView
from django.views.generic import DetailView
from django.views.generic import ListView
from django.views.generic import TemplateView
from django.views.generic import UpdateView
from django.contrib.auth.mixins import LoginRequiredMixin, PermissionRequiredMixin

from .forms import ProductForm
from .models import Product, Category
from django.shortcuts import render, get_object_or_404
from .services import ProductService


class HomeView(ListView):
    """CBV для главной страницы (список продуктов) - ОБЩЕДОСТУПНА"""

    model = Product
    template_name = "home.html"
    context_object_name = "products"

    def get_queryset(self):
        """Показываем только опубликованные продукты"""

        if not settings.CACHE_ENABLED:
            return Product.objects.filter(publishing_status="published")

        cache_key = "published_products"
        products = cache.get(cache_key)

        if products is None:
            products = list(
                Product.objects.filter(publishing_status="published")
            )
            cache.set(cache_key, products, 60 * 15)
        return products

    def get_context_data(self, **kwargs):
        """Добавляем заголовок в контекст"""

        context = super().get_context_data(**kwargs)
        context["title"] = "Skystore - Главная"
        return context


class ProductCreateView(LoginRequiredMixin, CreateView):
    """CBV для создания нового продукта только для АВТОРИЗОВАННЫХ"""

    model = Product
    form_class = ProductForm  # форма с валидацией
    template_name = "catalog/product_form.html"
    success_url = reverse_lazy("catalog:home")

    def get_context_data(self, **kwargs):
        """Добавляем заголовок в контекст"""

        context = super().get_context_data(**kwargs)
        context["title"] = "Создание нового продукта"
        return context

    def form_valid(self, form):
        """Действия при успешной валидации формы"""

        form.instance.owner = self.request.user
        messages.success(self.request, "Продукт успешно создан!")
        # Очищаем кеш ПОСЛЕ успешного создания
        response = super().form_valid(form)
        cache.delete("published_products")
        return response

    def form_invalid(self, form):
        """Действия при невалидной форме"""

        messages.error(self.request, "Исправьте ошибки в форме")
        return super().form_invalid(form)


class ProductUpdateView(LoginRequiredMixin, UpdateView):
    """CBV для редактирования существующего продукта только для АВТОРИЗОВАННЫХ"""

    model = Product
    form_class = ProductForm
    template_name = "catalog/product_form.html"

    def get_object(self, queryset=None):
        """Получаем объект или выбрасываем PermissionDenied"""

        obj = super().get_object(queryset)
        if obj.owner is None or obj.owner != self.request.user:
            raise PermissionDenied("Вы не являетесь владельцем этого продукта")
        return obj

    def get_success_url(self):
        """Перенаправляем на страницу продукта после редактирования"""

        return reverse_lazy("catalog:product_detail", kwargs={"pk": self.object.pk})

    def get_context_data(self, **kwargs):
        """Добавляем заголовок в контекст"""

        context = super().get_context_data(**kwargs)
        context["title"] = f"Редактирование: {self.object.name}"
        return context

    def form_valid(self, form):
        """Действия при успешной валидации формы"""

        messages.success(self.request, "Продукт успешно обновлен!")
        # Очищаем кеш ПОСЛЕ успешного создания
        response = super().form_valid(form)
        cache.delete("published_products")
        return response


class ProductDeleteView(LoginRequiredMixin, DeleteView):
    """CBV для удаления продукта только для АВТОРИЗОВАННЫХ"""

    model = Product
    template_name = "catalog/product_delete.html"
    success_url = reverse_lazy("catalog:home")

    def get_object(self, queryset=None):
        """Получаем объект с проверкой прав"""

        obj = super().get_object(queryset)

        is_moderator = self.request.user.groups.filter(name="Модератор продуктов").exists()
        is_owner = obj.owner is not None and obj.owner == self.request.user  # ← проверка на None

        if not (is_moderator or is_owner):
            raise PermissionDenied("Вы не можете удалить этот продукт")
        return obj

    def get_context_data(self, **kwargs):
        """Добавляем заголовок в контекст"""

        context = super().get_context_data(**kwargs)
        context["title"] = f"Удаление: {self.object.name}"
        return context

    def delete(self, request, *args, **kwargs):
        """Действия при удалении"""

        messages.success(self.request, "Продукт успешно удален!")
        # Очищаем кеш ПОСЛЕ успешного удаления
        response = super().delete(request, *args, **kwargs)
        cache.delete("published_products")
        return response


class ContactsView(LoginRequiredMixin, TemplateView):
    """CBV для страницы контактов только для АВТОРИЗОВАННЫХ"""

    template_name = "contacts.html"
    # Если нужно добавить контекст (например, заголовок)
    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        return context


@method_decorator(cache_page(60 * 15), name='dispatch')
class ProductDetailView(LoginRequiredMixin, DetailView):
    """CBV для отображения детальной информации о товаре только для АВТОРИЗОВАННЫХ"""

    model = Product
    template_name = "catalog/product_detail.html"
    context_object_name = "product"

    def get_context_data(self, **kwargs):
        """Добавляем заголовок в контекст"""

        context = super().get_context_data(**kwargs)
        context["title"] = f"{self.object.name} - Детальная информация"
        return context


class ProductUnpublishView( LoginRequiredMixin, PermissionRequiredMixin, UpdateView):
    model = Product
    permission_required = "catalog.can_unpublish_product"
    fields = []
    template_name = "catalog/product_unpublish_confirm.html"

    def form_valid(self, form):
        self.object.publishing_status = "draft"
        self.object.save()
        messages.success(self.request, f"Продукт '{self.object.name}' снят с публикации")
        # Очищаем кеш ПОСЛЕ успешного снятия с публикации
        response = super().form_valid(form)
        cache.delete("published_products")
        return response

    def get_success_url(self):
        return reverse_lazy("catalog:product_detail", kwargs={"pk": self.object.pk})


def products_by_category_view(request, category_id):
    """Представление для отображения продуктов категории"""

    cache_key = f"products_category_{category_id}"
    # Пытаемся получить из кеша
    products = cache.get(cache_key)
    # Если нет в кеше - получаем из БД
    if products is None:
        products = ProductService.get_products_by_category(category_id=category_id)
        cache.set(cache_key, products, 60 * 15)

    # Получаем категорию для заголовка
    category = get_object_or_404(Category, id=category_id)

    context = {
        'products': products,
        'category': category,
        'title': f'Товары в категории "{category.name}"'
    }

    return render(request, "catalog/products_by_category.html", context)
