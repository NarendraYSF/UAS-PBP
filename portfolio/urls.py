from django.urls import path

from portfolio import views

app_name = "portfolio"

urlpatterns = [
    path("ranking/", views.RankingListView.as_view(), name="ranking"),
    path("bookmarks/", views.BookmarkListView.as_view(), name="bookmark_list"),
    path("<slug:slug>/", views.public_portfolio, name="public_portfolio"),
    path("<slug:slug>/qr/", views.portfolio_qr, name="portfolio_qr"),
    path("<slug:slug>/pdf/", views.portfolio_pdf, name="portfolio_pdf"),
    path("<slug:slug>/bookmark/", views.toggle_bookmark, name="toggle_bookmark"),
]
