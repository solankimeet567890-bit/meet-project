from django.contrib import admin
from django.utils import timezone

from .models import BloodDonationRecord, BloodGroupVerificationRequest, Donor, DonorProfile


class DonorProfileInline(admin.StackedInline):
    model = DonorProfile
    can_delete = False
    extra = 0


@admin.register(Donor)
class DonorAdmin(admin.ModelAdmin):
    list_display = (
        'donor_code',
        'user',
        'blood_group',
        'pending_blood_group',
        'blood_group_status',
        'is_eligible',
        'created_at',
    )
    list_filter = ('blood_group', 'blood_group_status', 'is_eligible')
    search_fields = ('donor_code', 'user__username', 'user__email', 'user__first_name', 'user__last_name')
    readonly_fields = ('donor_code', 'created_at', 'updated_at')
    inlines = [DonorProfileInline]
    actions = ['approve_blood_group_verification']

    @admin.action(description='Verify and approve selected donors blood group')
    def approve_blood_group_verification(self, request, queryset):
        now = timezone.now()
        updated = 0
        for donor in queryset:
            if donor.pending_blood_group:
                donor.blood_group = donor.pending_blood_group
                donor.pending_blood_group = ''
            donor.blood_group_status = 'verified'
            donor.blood_group_verified_at = now
            donor.save()
            donor.verification_requests.filter(status='pending').update(
                status='approved',
                reviewed_by=request.user,
                reviewed_at=now,
            )
            updated += 1
        self.message_user(request, f'Verified blood group for {updated} donor(s).')


@admin.register(BloodDonationRecord)
class BloodDonationRecordAdmin(admin.ModelAdmin):
    list_display = (
        'donation_code',
        'donor',
        'donation_date',
        'blood_group_at_donation',
        'donation_type',
        'units_donated',
        'volume_ml',
        'donation_center',
        'status',
    )
    list_filter = ('status', 'donation_type', 'blood_group_at_donation', 'donation_date')
    search_fields = ('donation_code', 'donor__donor_code', 'donor__user__username', 'donation_center')
    readonly_fields = ('donation_code', 'created_at')


@admin.register(BloodGroupVerificationRequest)
class BloodGroupVerificationRequestAdmin(admin.ModelAdmin):
    list_display = (
        'donor',
        'previous_blood_group',
        'requested_blood_group',
        'status',
        'reviewed_by',
        'created_at',
    )
    list_filter = ('status', 'requested_blood_group')
    search_fields = ('donor__donor_code', 'donor__user__username')
    actions = ['approve_requests', 'reject_requests']

    @admin.action(description='Approve selected blood group verification requests')
    def approve_requests(self, request, queryset):
        now = timezone.now()
        for req in queryset.filter(status='pending'):
            donor = req.donor
            donor.blood_group = req.requested_blood_group
            donor.pending_blood_group = ''
            donor.blood_group_status = 'verified'
            donor.blood_group_verified_at = now
            donor.save()
            req.status = 'approved'
            req.reviewed_by = request.user
            req.reviewed_at = now
            req.save()

    @admin.action(description='Reject selected blood group verification requests')
    def reject_requests(self, request, queryset):
        now = timezone.now()
        for req in queryset.filter(status='pending'):
            donor = req.donor
            donor.pending_blood_group = ''
            if donor.blood_group_verified_at:
                donor.blood_group_status = 'verified'
            else:
                donor.blood_group_status = 'unverified'
            donor.save()
            req.status = 'rejected'
            req.reviewed_by = request.user
            req.reviewed_at = now
            req.save()
