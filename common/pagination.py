"""统一分页配置：默认每页 20 条，客户端可通过 page_size 调整，上限 100。"""

from rest_framework.pagination import PageNumberPagination


class StandardPagination(PageNumberPagination):
    page_size = 20
    page_size_query_param = "page_size"
    max_page_size = 100
