from typing import Any

from .models import Product, Category

class ProductService:
    """Сервисный класс для работы с продуктами
    """
    @staticmethod
    def get_products_by_category(category_id=None, category_name=None, only_published=True):
        """
        Возвращает список всех продуктов в указанной категории
        """
        queryset = Product.objects.all()   # используем queryset как "черновик"

        # Фильтрация по статусу публикации
        if only_published:
            queryset = queryset.filter(publishing_status='published')

        # Находим категорию
        if category_id:
            category = Category.objects.get(id=category_id)
        elif category_name:
            category = Category.objects.get(name=category_name)
        else:
            raise ValueError("Должен быть указан id категории или ее название")

        # Фильтруем продукты по категории
        products = queryset.filter(category=category)

        return products
