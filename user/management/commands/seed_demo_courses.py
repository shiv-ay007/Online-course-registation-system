from decimal import Decimal

from django.core.management.base import BaseCommand
from django.utils.text import slugify

from user.models import Course, category, mylecture, mytask, notes


COURSE_DEFINITIONS = [
    {
        "title": "Python Full Stack Development",
        "summary": "Learn Python, Django, APIs and deployment with real-world mini projects.",
        "description": "A complete beginner-to-advanced path covering Python basics, Django development, REST APIs, authentication, databases and production deployment.",
        "price": Decimal("4999.00"),
        "thumbnail": "static/images/python.webp",
        "category_hint": "python",
        "features": [
            "Core Python programming and OOP",
            "Django projects with authentication",
            "REST API basics and deployment",
        ],
        "lecture": "Build your first Python and Django project from scratch.",
    },
    {
        "title": "Java Programming Mastery",
        "summary": "Object-oriented Java, core syntax, collections and interview-focused problem solving.",
        "description": "This course helps students build a strong Java foundation with hands-on coding practice, OOP, collections, exception handling and practical exercises.",
        "price": Decimal("3499.00"),
        "thumbnail": "static/images/java.webp",
        "category_hint": "java",
        "features": [
            "Java syntax and OOP concepts",
            "Collections, arrays and strings",
            "Interview-oriented coding practice",
        ],
        "lecture": "Start with Java syntax, classes and object-oriented thinking.",
    },
    {
        "title": "Web Development Bootcamp",
        "summary": "HTML, CSS, JavaScript, Bootstrap and responsive website building in one path.",
        "description": "Students learn the complete frontend journey including semantic HTML, modern CSS, Bootstrap, JavaScript interactions and responsive page building.",
        "price": Decimal("3999.00"),
        "thumbnail": "static/images/category.png",
        "category_hint": "web",
        "features": [
            "Responsive HTML and CSS layouts",
            "Bootstrap components and grid system",
            "JavaScript interactions for websites",
        ],
        "lecture": "Create your first responsive landing page and understand the frontend workflow.",
    },
    {
        "title": "JavaScript Projects Lab",
        "summary": "Build practical JavaScript projects to strengthen DOM, ES6 and browser logic.",
        "description": "A project-based JavaScript program focused on DOM manipulation, events, ES6 syntax, asynchronous basics and small browser applications.",
        "price": Decimal("2999.00"),
        "thumbnail": "static/images/w1.png",
        "category_hint": "script",
        "features": [
            "DOM manipulation and events",
            "ES6 syntax and modern JS patterns",
            "Project-based browser apps",
        ],
        "lecture": "Use JavaScript to control page elements, events and interactive UI.",
    },
    {
        "title": "C Programming Fundamentals",
        "summary": "Strong programming basics with C syntax, logic building and problem solving.",
        "description": "This course builds programming confidence through variables, loops, functions, arrays, pointers and structured problem-solving in C.",
        "price": Decimal("2499.00"),
        "thumbnail": "static/images/c lang.webp",
        "category_hint": "information",
        "features": [
            "C syntax and control statements",
            "Functions, arrays and pointers",
            "Logic building for coding interviews",
        ],
        "lecture": "Understand problem solving through C variables, loops and functions.",
    },
    {
        "title": "C# Desktop Development",
        "summary": "Learn C# basics, OOP and .NET-oriented application development concepts.",
        "description": "Students explore C# syntax, classes, exception handling, collections and the foundations required for .NET application development.",
        "price": Decimal("3299.00"),
        "thumbnail": "static/images/csharp logo.png",
        "category_hint": "computer",
        "features": [
            "C# syntax and OOP",
            ".NET development concepts",
            "Hands-on exercises and assignments",
        ],
        "lecture": "Get started with C# syntax, classes and properties in a guided session.",
    },
    {
        "title": "PHP and MySQL Development",
        "summary": "Build dynamic websites using PHP, forms, sessions and MySQL integration.",
        "description": "A practical backend course where students build dynamic pages, connect forms to databases and understand sessions, CRUD and validation in PHP.",
        "price": Decimal("2799.00"),
        "thumbnail": "static/images/php logo.webp",
        "category_hint": "web",
        "features": [
            "PHP syntax and backend basics",
            "MySQL database integration",
            "Forms, CRUD and sessions",
        ],
        "lecture": "Create your first dynamic PHP page connected to a database-ready flow.",
    },
    {
        "title": "Bootstrap UI Builder",
        "summary": "Design responsive pages quickly using Bootstrap utilities, components and layouts.",
        "description": "This course is focused on layout building, grid usage, cards, forms, navbars and polished responsive design using Bootstrap.",
        "price": Decimal("1999.00"),
        "thumbnail": "static/images/bootstrap.png",
        "category_hint": "web",
        "features": [
            "Responsive grid and layout system",
            "Cards, forms and navbars",
            "Fast UI building with utilities",
        ],
        "lecture": "Build a clean responsive website section using Bootstrap components.",
    },
    {
        "title": "Android App Starter",
        "summary": "Understand Android app flow, UI screens and beginner mobile application concepts.",
        "description": "An introductory Android course for beginners covering app screens, layouts, navigation, state and app-building fundamentals.",
        "price": Decimal("4599.00"),
        "thumbnail": "static/images/user1.webp",
        "category_hint": "android",
        "features": [
            "Android app structure basics",
            "UI screen and navigation flow",
            "Beginner-friendly mobile concepts",
        ],
        "lecture": "Explore Android app structure, activities and simple screen design.",
    },
    {
        "title": "Photoshop for Digital Design",
        "summary": "Create banners, social posts and design assets with Photoshop workflows.",
        "description": "Students learn image editing, poster making, social creative design, layers, typography and practical digital design workflows in Photoshop.",
        "price": Decimal("1799.00"),
        "thumbnail": "static/images/image1.jpg",
        "category_hint": "photo",
        "features": [
            "Layers, tools and image editing",
            "Poster and social media creatives",
            "Practical design workflow",
        ],
        "lecture": "Start editing images and creating professional-looking digital assets.",
    },
]


class Command(BaseCommand):
    help = "Create or update 10 demo courses with thumbnails and starter learning resources."

    def handle(self, *args, **options):
        categories = list(category.objects.all())
        if not categories:
            self.stdout.write(self.style.ERROR("No categories found. Please create at least one category first."))
            return

        created_count = 0
        updated_count = 0

        for index, data in enumerate(COURSE_DEFINITIONS, start=1):
            selected_category = self._pick_category(categories, data["category_hint"])
            course, created = Course.objects.update_or_create(
                slug=slugify(data["title"]),
                defaults={
                    "title": data["title"],
                    "summary": data["summary"],
                    "description": data["description"],
                    "price": data["price"],
                    "thumbnail": data["thumbnail"],
                    "category": selected_category,
                    "batch": None,
                    "features": "\n".join(data["features"]),
                    "is_active": True,
                },
            )
            if created:
                created_count += 1
            else:
                updated_count += 1

            mylecture.objects.update_or_create(
                course=course,
                title=f"{course.title} - Starter Lecture",
                defaults={
                    "category": selected_category,
                    "video_info": data["lecture"],
                    "vlink": "https://www.youtube.com/watch?v=dQw4w9WgXcQ",
                    "is_published": True,
                },
            )
            notes.objects.update_or_create(
                course=course,
                title=f"{course.title} - Quick Notes",
                defaults={
                    "batch": getattr(selected_category, "batch_name", None),
                    "notes_info": f"Quick revision notes for {course.title}.",
                    "is_published": True,
                },
            )
            mytask.objects.update_or_create(
                course=course,
                title=f"{course.title} - Practice Task",
                defaults={
                    "batch": getattr(selected_category, "batch_name", None),
                    "task_info": f"Complete the starter practice task for {course.title}.",
                    "is_published": True,
                },
            )

            self.stdout.write(f"{index}. Ready: {course.title}")

        self.stdout.write(
            self.style.SUCCESS(
                f"Demo courses synced successfully. Created: {created_count}, Updated: {updated_count}."
            )
        )

    def _pick_category(self, categories, hint):
        hint = hint.lower()
        for item in categories:
            if hint in (item.title or "").lower():
                return item
        return categories[0]
