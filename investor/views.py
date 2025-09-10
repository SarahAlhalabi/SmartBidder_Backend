from rest_framework.views import APIView
from rest_framework.response import Response
from rest_framework.permissions import IsAuthenticated
from django.db.models import Max, Q
from .models import Negotiation
from django.contrib.auth import get_user_model
from projectOwner.models import Project
User = get_user_model()
from rest_framework import generics, permissions, status
from projectOwner.serializer import ProjectDetailsSerializer
from rest_framework.views import APIView
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from .models import Negotiation
from rest_framework.generics import RetrieveAPIView
from rest_framework.permissions import IsAuthenticated
from rest_framework.exceptions import PermissionDenied
from django.db.models import Q, Max, Count, Case, When, BooleanField
from rest_framework.views import APIView
from rest_framework.response import Response
from rest_framework.permissions import IsAuthenticated
from django.db.models import Max
from .models import Negotiation, Project  # تأكد من استيراد النماذج الضرورية
from .models import InvestmentOffer
from .serializer import NegotiationSerializer
from rest_framework.views import APIView
from rest_framework.response import Response
from rest_framework.permissions import IsAuthenticated
from django.shortcuts import get_object_or_404
from .models import InvestmentOffer, Negotiation
from .serializer import NegotiationSerializer
from django.db.models import Q
from rest_framework.exceptions import PermissionDenied
from rest_framework import generics, permissions
from django.db.models import Q
from .serializer import ProjectFundingSerializer
from rest_framework import generics, permissions
from rest_framework.exceptions import PermissionDenied
from rest_framework.response import Response
from rest_framework import status
from rest_framework.views import APIView
from rest_framework.response import Response
from django.db.models import Q
from projectOwner.serializer import ProjectSerializer
from .models import Project, InvestmentOffer,Investor
from .serializer import InvestmentOfferCreateSerializer
from django.utils import timezone
import datetime
from django.db.models import Q
from rest_framework.views import APIView
from rest_framework.response import Response
# عرض جميع المحادثات
class ConversationsListAPIView(APIView):
    permission_classes = [IsAuthenticated]

    def get(self, request):
        user = request.user

        conversations = []

        if user.role == 'owner':
            # جميع العروض التي تخص مشاريع صاحب المشروع
            offers = InvestmentOffer.objects.filter(project__owner__user=user)

            for offer in offers:
                # آخر رسالة مرتبطة بهذا العرض
                last_msg = offer.messages.order_by('-timestamp').first()  # related_name="messages" في Negotiation

                # عدد الرسائل المرسلة من صاحب المشروع (Owner) في هذا العرض
                owner_started = offer.messages.filter(sender=user).exists()

                # هل هناك رسائل غير مقروءة من الطرف الآخر؟
                unread_exists = offer.messages.filter(is_read=False).exclude(sender=user).exists()

                other_user = offer.investor.user

                try:
                    profile_picture = request.build_absolute_uri(other_user.investor.profile_picture.url) \
                        if other_user.investor.profile_picture else None
                except:
                    profile_picture = None

                conversations.append({
                    'offer_id': offer.id,
                    'other_user_id': other_user.id,
                    'other_user_full_name': other_user.full_name,
                    'last_message': last_msg.message if last_msg else "",
                    'last_message_time': last_msg.timestamp if last_msg else None,
                    'is_read': not unread_exists,
                    'project_title': offer.project.title,
                    'profile_picture': profile_picture,
                })

        elif user.role == 'investor':
            try:
                investor = user.investor
            except Investor.DoesNotExist:
                return Response({'detail': 'Investor profile not found.'}, status=404)

            # كل عروض المستثمر
            offers = InvestmentOffer.objects.filter(investor=investor)

            for offer in offers:
                # آخر رسالة مرتبطة بهذا العرض
                last_msg = offer.messages.order_by('-timestamp').first()

                # هل بدأ صاحب المشروع الرسائل؟
                owner_started = offer.messages.filter(sender=offer.project.owner.user).exists()

                # فقط إذا بدأ صاحب المشروع المحادثة، أظهرها
                if not owner_started:
                    continue

                unread_exists = offer.messages.filter(is_read=False).exclude(sender=user).exists()

                other_user = offer.project.owner.user

                try:
                    profile_picture = request.build_absolute_uri(other_user.project_owner_profile.profile_picture.url) \
                        if other_user.project_owner_profile.profile_picture else None
                except:
                    profile_picture = None

                conversations.append({
                    'offer_id': offer.id,
                    'other_user_id': other_user.id,
                    'other_user_full_name': other_user.full_name,
                    'last_message': last_msg.message if last_msg else "",
                    'last_message_time': last_msg.timestamp if last_msg else None,
                    'is_read': not unread_exists,
                    'project_title': offer.project.title,
                    'profile_picture': profile_picture,
                })

        else:
            return Response({'detail': 'Unauthorized'}, status=403)

        # ترتيب المحادثات حسب آخر رسالة (التواريخ التي None تعتبر قديمة جدًا)
        def get_sort_key(x):
            dt = x['last_message_time']
            if dt is None:
                return timezone.make_aware(datetime.datetime.min)
            if timezone.is_naive(dt):
                dt = timezone.make_aware(dt)
            return dt

        conversations.sort(key=get_sort_key, reverse=True)

        return Response(conversations)

#تعيين الرسائل كمقروءة
class MarkMessagesReadAPIView(APIView):
    permission_classes = [IsAuthenticated]

    def post(self, request, offer_id):
        user = request.user

        Negotiation.objects.filter(
            offer_id=offer_id,
            is_read=False
        ).exclude(sender=user).update(is_read=True)

        return Response({"detail": "Messages marked as read."})
# إرسال رسالة

class SendMessageAPIView(APIView):
    permission_classes = [IsAuthenticated]

    def post(self, request, offer_id):
        user = request.user
        message = request.data.get('message')

        if not message:
            return Response({'detail': 'Message content is required.'}, status=400)

        offer = get_object_or_404(InvestmentOffer, id=offer_id)

        if user.role == 'owner':
            if offer.project.owner.user != user:
                return Response({'detail': 'Unauthorized'}, status=403)

        elif user.role == 'investor':
            try:
                investor = user.investor
            except Investor.DoesNotExist:
                return Response({'detail': 'Investor profile not found.'}, status=404)

            if offer.investor != investor:
                return Response({'detail': 'Unauthorized'}, status=403)

            # ✅ التحقق إن صاحب المشروع بدأ المحادثة
            has_owner_message = Negotiation.objects.filter(
                offer=offer,
                sender=offer.project.owner.user  # تأكد أن العلاقة صحيحة
            ).exists()

            if not has_owner_message:
                return Response({
                    'detail': 'You cannot start the negotiation. Please wait for the project owner to initiate.'
                }, status=403)

        else:
            return Response({'detail': 'Unauthorized role'}, status=403)

        # ✅ إنشاء الرسالة الجديدة
        negotiation = Negotiation.objects.create(
            offer=offer,
            sender=user,
            message=message,
            is_read=False
        )

        serializer = NegotiationSerializer(negotiation, context={'request': request})
        return Response(serializer.data, status=201)



#عرض تفاصيل محادثة معينة
class ConversationDetailAPIView(APIView):
    permission_classes = [IsAuthenticated]

    def get(self, request, offer_id):
        user = request.user
        offer = InvestmentOffer.objects.filter(id=offer_id).first()

        if not offer:
            return Response({'detail': 'Offer not found'}, status=404)

        if not (
            (user.role == 'owner' and offer.project.owner.user == user) or
            (user.role == 'investor' and hasattr(user, 'investor') and offer.investor == user.investor)
        ):
            return Response({'detail': 'Unauthorized access'}, status=403)

        other_user = offer.project.owner.user if user.role == 'investor' else offer.investor.user

        negotiations = Negotiation.objects.filter(
            offer=offer
        ).filter(
            Q(sender=user) | Q(sender=other_user)
        ).order_by('timestamp')

        unread_messages = negotiations.filter(is_read=False).exclude(sender=user)
        unread_messages.update(is_read=True)

        serializer = NegotiationSerializer(negotiations, many=True, context={'request': request})
        return Response(serializer.data)

#عرض تفاصبل المشروع للمسثمر 
class ProjectDetailView(generics.RetrieveAPIView):
    queryset = Project.objects.all()
    serializer_class = ProjectDetailsSerializer
    permission_classes = [IsAuthenticated]

    def get_object(self):
        user = self.request.user
        if not hasattr(user, 'role') or user.role != 'investor':
            raise PermissionDenied("فقط المستثمر يمكنه رؤية تفاصيل المشروع.")
        return super().get_object()

    def get_serializer_context(self):
        context = super().get_serializer_context()
        context.update({"request": self.request})
        return context

#عرض المشاريع للمستثمر
class ProjectFundingOnlyListView(generics.ListAPIView):
    serializer_class = ProjectFundingSerializer
    permission_classes = [IsAuthenticated]

    def get_queryset(self):
        user = self.request.user

        if not hasattr(user, 'role') or user.role != 'investor':
            raise PermissionDenied("فقط المستثمر يمكنه رؤية هذه المشاريع.")

        return Project.objects.filter(
            Q(status='active') | Q(status='under_negotiation')
        )

    def get_serializer_context(self):
        context = super().get_serializer_context()
        context.update({"request": self.request})
        return context

from projectOwner.utils import auto_close_project_if_expired

class CreateInvestmentOfferView(generics.CreateAPIView):
    serializer_class = InvestmentOfferCreateSerializer
    permission_classes = [permissions.IsAuthenticated]

    def perform_create(self, serializer):
        user = self.request.user

        if not hasattr(user, 'role') or user.role != 'investor':
            raise PermissionDenied("Only investors can send offers.")

        project_id = self.kwargs.get('project_id')
        project = get_object_or_404(Project, id=project_id)

        # 🔴 التحقق إذا المستثمر قدم عرض سابق لهذا المشروع
        existing_offer = InvestmentOffer.objects.filter(investor=user.investor, project=project).first()
        if existing_offer:
            raise PermissionDenied("You have already submitted an offer for this project.")

        # إذا ما في عرض سابق، بيتم إنشاء عرض جديد
        offer = serializer.save(investor=user.investor, project=project)

        # التحقق من إغلاق المشروع تلقائيًا بعد العرض
        auto_close_project_if_expired(project)


class FilteredProjectList(APIView):
    def get(self, request):
        # فلترة المشاريع التي حالتها active أو under_negotiation
        projects = Project.objects.filter(Q(status='active') | Q(status='under_negotiation'))

        category = request.GET.get('category')
        readiness_level = request.GET.get('readiness_level')
        min_funding = request.GET.get('min_funding')
        max_funding = request.GET.get('max_funding')
        max_roi_period = request.GET.get('max_roi_period')
        sort_by = request.GET.get('sort_by')

        # فلتر التصنيف
        if category and category != 'all':
            projects = projects.filter(category=category)

        # فلتر الجاهزية
        if readiness_level and readiness_level != 'all':
            projects = projects.filter(readiness_level=readiness_level)

        # فلتر التمويل
        if min_funding:
            projects = projects.filter(feasibility_study_funding_required_gte=min_funding)

        if max_funding:
            projects = projects.filter(feasibility_study_funding_required_lte=max_funding)

        # فلتر فترة استرداد رأس المال
        if max_roi_period:
            projects = projects.filter(feasibility_study_roi_period_months_lte=max_roi_period)

        # ترتيب النتائج
        if sort_by == 'newest':
            projects = projects.order_by('-created_at')
        elif sort_by == 'oldest':
            projects = projects.order_by('created_at')

        serializer = ProjectSerializer(projects, many=True)
        return Response(serializer.data)


# views.py
from rest_framework.views import APIView
from rest_framework.response import Response
from rest_framework.permissions import IsAuthenticated
from django.db.models import Sum
from .serializer import OfferStatisticsSerializer
#عرض من عند صفحه العروض من فوق تبع كم عرض مقدك وهدول الشغلات
class InvestorOfferStatisticsAPIView(APIView):
    permission_classes = [IsAuthenticated]

    def get(self, request):
        user = request.user

        if not hasattr(user, 'investor'):
            return Response({'detail': 'User is not an investor.'}, status=403)

        offers = InvestmentOffer.objects.filter(investor=user.investor)

        total_offers = offers.count()
        pending_offers = offers.filter(status='pending').count()
        accepted_offers = offers.filter(status='accepted').count()
        rejected_offers = offers.filter(status='rejected').count()
        total_invested_amount = offers.filter(status='accepted').aggregate(
            total=Sum('amount'))['total'] or 0

        data = {
            "total_offers": total_offers,
            "pending_offers": pending_offers,
            "accepted_offers": accepted_offers,
            "rejected_offers": rejected_offers,
            "total_invested_amount": total_invested_amount,
        }

        serializer = OfferStatisticsSerializer(data)
        return Response(serializer.data)

from .serializer import InvestmentOfferSerializer



from rest_framework.views import APIView
from rest_framework.response import Response
from rest_framework.permissions import IsAuthenticated
from rest_framework import status

class MyOffersListAPIView(APIView):
    permission_classes = [IsAuthenticated]

    def get(self, request):
        user = request.user

        # تحقق من أن المستخدم هو مستثمر
        if getattr(user, 'role', None) != 'investor':
            return Response({'detail': 'Unauthorized'}, status=status.HTTP_403_FORBIDDEN)

        investor = getattr(user, 'investor', None)
        if not investor:
            return Response({'detail': 'Investor profile not found.'}, status=status.HTTP_404_NOT_FOUND)

        # جلب كل العروض المقدمة من هذا المستثمر مع المشروع المرتبط
        offers = InvestmentOffer.objects.filter(investor=investor).select_related('project')

        serializer = InvestmentOfferSerializer(offers, many=True, context={'request': request})
        return Response(serializer.data, status=status.HTTP_200_OK)





from rest_framework import generics, permissions
from .serializer import InvestorUpdateSerializer

class UpdateInvestorProfileView(generics.RetrieveUpdateAPIView):
    serializer_class = InvestorUpdateSerializer
    permission_classes = [permissions.IsAuthenticated]

    def get_object(self):
        return self.request.user.investor


from accounts.models import Notification
class RejectOfferView(APIView):
    permission_classes = [permissions.IsAuthenticated]

    def post(self, request, offer_id):
        try:
            offer = InvestmentOffer.objects.select_related('project__owner__user').get(id=offer_id)
        except InvestmentOffer.DoesNotExist:
            return Response({"detail": "Offer not found."}, status=status.HTTP_404_NOT_FOUND)

        if offer.project.owner.user != request.user:
            return Response({"detail": "You are not authorized to reject this offer."}, status=status.HTTP_403_FORBIDDEN)

        offer.status = 'rejected'
        offer.rejection_reason = 'owner_rejected'  # إذا عندك الحقل في الموديل
        offer.save(update_fields=['status'])

        # إشعار المستثمر بأن العرض رفضه صاحب المشروع
        message = f"Your investment offer for the project '{offer.project.title}' has been rejected by the project owner."
        Notification.objects.create(user=offer.investor.user, message=message)

        return Response({"detail": "Offer rejected successfully."}, status=status.HTTP_200_OK)


from rest_framework.views import APIView
from rest_framework.response import Response
from rest_framework.permissions import AllowAny

from investor.models import Investor
from projectOwner.models import ProjectOwner
from .serializer import InvestorSerializer, ProjectOwnerSerializer 
class TopInvestorsAPIView(APIView):
    permission_classes = [AllowAny]

    def get(self, request):
        investors = Investor.objects.all().order_by('-rating_score')[:10]
        serializer = InvestorSerializer(investors, many=True, context={'request': request})
        return Response(serializer.data)
