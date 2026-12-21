from django.shortcuts import render

# 아직 데이터베이스를 쓰지 않으므로 모임 데이터를 여기에 직접 적어 둔다.
STUDIES = [
    {
        "id": 1,
        "title": "파이썬 첫걸음",
        "category": "프로그래밍",
        "schedule": "매주 화요일 저녁 7시",
        "place": "온라인(Zoom)",
        "members": 5,
        "capacity": 8,
        "is_open": True,
        "description": "파이썬 기초 문법을 함께 공부하고 매주 작은 프로그램을 만든다.",
    },
    {
        "id": 2,
        "title": "한 달에 한 권 독서 모임",
        "category": "독서",
        "schedule": "매월 마지막 토요일 오전 10시",
        "place": "강남역 근처 카페",
        "members": 10,
        "capacity": 10,
        "is_open": False,
        "description": "한 달 동안 같은 책을 읽고 만나서 이야기를 나눈다.",
    },
    {
        "id": 3,
        "title": "출근 전 영어 회화",
        "category": "외국어",
        "schedule": "매주 월·수·금 아침 7시",
        "place": "온라인(Google Meet)",
        "members": 3,
        "capacity": 6,
        "is_open": True,
        "description": "출근 전 30분 동안 주제 하나를 정해 영어로 대화한다.",
    },
]


def home(request):
    open_count = sum(1 for study in STUDIES if study["is_open"])
    return render(request, "studies/home.html", {"open_count": open_count})


def about(request):
    return render(request, "studies/about.html")


def study_list(request):
    return render(request, "studies/study_list.html", {"studies": STUDIES})
