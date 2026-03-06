"""
Seed command — Steel plant maintenance scenario.
Creates customers, users, intervention types, cases and site interventions.

Usage:
    python manage.py seed_data
"""
from datetime import timedelta
from django.core.management.base import BaseCommand
from django.utils import timezone

from authentication.models import User
from cases.models import (
    Case, CaseAttachment, Customer, InterventionType, Notification, SiteIntervention,
)

NOW = timezone.now()


class Command(BaseCommand):
    help = 'Populate the database with steel-plant maintenance sample data'

    # ── helpers ─────────────────────────────────────────────────────────────

    def _user(self, email, first, last, role, customer=None):
        if User.objects.using('app').filter(email=email).exists():
            return User.objects.using('app').get(email=email)
        return User.objects.db_manager('app').create_user(
            email=email, password='demo123',
            first_name=first, last_name=last,
            role=role, customer=customer,
        )

    def _case(self, **kwargs):
        number = kwargs['case_number']
        if Case.objects.using('app').filter(case_number=number).exists():
            return Case.objects.using('app').get(case_number=number)
        obj = Case(**kwargs)
        obj.save(using='app')
        return obj

    def _intervention(self, **kwargs):
        case = kwargs['case']
        tech = kwargs['field_technician']
        if SiteIntervention.objects.using('app').filter(case=case, field_technician=tech).exists():
            return SiteIntervention.objects.using('app').get(case=case, field_technician=tech)
        obj = SiteIntervention(**kwargs)
        obj.save(using='app')
        return obj

    def _notify(self, recipient, title, body):
        Notification(
            recipient=recipient, title=title, body=body,
            sent_at=NOW - timedelta(hours=1),
        ).save(using='app')

    # ── main ────────────────────────────────────────────────────────────────

    def handle(self, *args, **options):
        self.stdout.write('Seeding steel-plant maintenance data...')

        # ── Customers ────────────────────────────────────────────────────────
        acn = self._get_or_create_customer(
            name='Acciaierie del Nord S.p.A.',
            code='ACN',
            address='Via dell\'Industria 12, 25100 Brescia BS',
            contact_email='manutenzione@acciaierie-nord.it',
            contact_phone='+39 030 3456789',
        )
        frl = self._get_or_create_customer(
            name='Ferriera Lombarda S.r.l.',
            code='FRL',
            address='Zona Industriale Est, 24060 Castelli Calepio BG',
            contact_email='impianti@ferriera-lombarda.it',
            contact_phone='+39 035 8912340',
        )
        sda = self._get_or_create_customer(
            name='Siderurgica Adriatica S.p.A.',
            code='SDA',
            address='Contrada Tamburi, 74123 Taranto TA',
            contact_email='tecnico@siderurgica-adriatica.it',
            contact_phone='+39 099 4521678',
        )
        gms = self._get_or_create_customer(
            name='Gruppo Metalli Sud S.r.l.',
            code='GMS',
            address='Via Bagnoli 88, 80125 Napoli NA',
            contact_email='maint@gruppometallistid.it',
            contact_phone='+39 081 7654321',
        )
        self.stdout.write(self.style.SUCCESS('  [OK] Customers'))

        # ── Intervention types ───────────────────────────────────────────────
        it_mech = self._get_or_create_itype('MECH_REP', 'Mechanical Repair',
            'Repair of mechanical components: gearboxes, bearings, shafts, couplings.')
        it_elec = self._get_or_create_itype('ELEC_REP', 'Electrical Repair',
            'Repair of electrical panels, motors, sensors and control systems.')
        it_hyd  = self._get_or_create_itype('HYD_REP', 'Hydraulic System Repair',
            'Repair and replacement of hydraulic cylinders, pumps, valves and hoses.')
        it_weld = self._get_or_create_itype('WELD', 'Welding & Structural Repair',
            'Structural welding, crack repair and reinforcement of load-bearing elements.')
        it_prev = self._get_or_create_itype('PREV_MAINT', 'Preventive Maintenance',
            'Scheduled inspections, lubrication, alignment checks and measurements.')
        it_refr = self._get_or_create_itype('REFRACT', 'Refractory Lining Repair',
            'Replacement and patching of refractory bricks and castable linings.')
        self.stdout.write(self.style.SUCCESS('  [OK] Intervention types'))

        # ── Users ────────────────────────────────────────────────────────────
        cm1 = self._user('marco.rossi@fieldmanager.io',    'Marco',    'Rossi',    'case_manager')
        cm2 = self._user('giulia.ferrari@fieldmanager.io', 'Giulia',   'Ferrari',  'case_manager')
        ft1 = self._user('antonio.bianchi@fieldmanager.io','Antonio',  'Bianchi',  'field_technician')
        ft2 = self._user('sara.conti@fieldmanager.io',     'Sara',     'Conti',    'field_technician')
        ft3 = self._user('luigi.ricci@fieldmanager.io',    'Luigi',    'Ricci',    'field_technician')
        ft4 = self._user('elena.marino@fieldmanager.io',   'Elena',    'Marino',   'field_technician')
        cc1 = self._user('direttore@acciaierie-nord.it',   'Roberto',  'Fontana',  'customer_contact', acn)
        cc2 = self._user('impianti@ferriera-lombarda.it',  'Carmela',  'Esposito', 'customer_contact', frl)
        self.stdout.write(self.style.SUCCESS('  [OK] Users'))

        # ── Cases ────────────────────────────────────────────────────────────
        c01 = self._case(
            case_number='ACN-2024-001',
            status='closed', priority='critical',
            customer=acn, case_manager=cm1, customer_contact=cc1,
            intervention_type=it_refr.code,
            site_address='Altoforno 3 — Acciaierie del Nord, Brescia',
            site_lat='45.5416', site_lng='10.2118',
            title='Refractory lining failure — Blast Furnace 3',
            description=(
                'Critical erosion of refractory bricks in tuyere zone of BF3. '
                'Risk of thermal breakthrough. Immediate patching with castable required.'
            ),
            incident_date=(NOW - timedelta(days=45)).date(),
            estimated_duration=480,
            sla_deadline=NOW - timedelta(days=44),
            source='manual',
            created_at=NOW - timedelta(days=45),
            closed_at=NOW - timedelta(days=40),
            closure_notes='Emergency patching completed. BF3 back in operation within SLA.',
        )
        c02 = self._case(
            case_number='ACN-2024-002',
            status='intervention', priority='high',
            customer=acn, case_manager=cm1, customer_contact=cc1,
            intervention_type=it_mech.code,
            site_address='Laminatoio a caldo — Acciaierie del Nord, Brescia',
            site_lat='45.5420', site_lng='10.2125',
            title='Hot rolling mill — gearbox vibration anomaly',
            description=(
                'Excessive vibration detected on stand F4 gearbox. '
                'Oil analysis shows metallic particles. Bearing replacement required.'
            ),
            incident_date=(NOW - timedelta(days=5)).date(),
            estimated_duration=360,
            sla_deadline=NOW + timedelta(days=2),
            source='manual',
            created_at=NOW - timedelta(days=5),
        )
        c03 = self._case(
            case_number='ACN-2024-003',
            status='assessment', priority='medium',
            customer=acn, case_manager=cm1,
            intervention_type=it_elec.code,
            site_address='Cabina elettrica MV — Acciaierie del Nord, Brescia',
            site_lat='45.5410', site_lng='10.2110',
            title='MV switchboard — earth fault relay misoperation',
            description=(
                'Relay F27 on feeder 6 triggered a nuisance trip. '
                'Requires insulation testing and relay calibration.'
            ),
            incident_date=(NOW - timedelta(days=2)).date(),
            estimated_duration=240,
            sla_deadline=NOW + timedelta(days=5),
            source='email_ai',
            created_at=NOW - timedelta(days=2),
        )
        c04 = self._case(
            case_number='FRL-2024-001',
            status='intervention', priority='critical',
            customer=frl, case_manager=cm2, customer_contact=cc2,
            intervention_type=it_hyd.code,
            site_address='Colata continua n.2 — Ferriera Lombarda, Castelli Calepio',
            site_lat='45.6748', site_lng='9.9300',
            title='Continuous caster #2 — hydraulic oscillator failure',
            description=(
                'Mould oscillator hydraulic cylinder leaked seal. '
                'Casting stopped. Cylinder replacement and hydraulic flush required.'
            ),
            incident_date=(NOW - timedelta(days=1)).date(),
            estimated_duration=600,
            sla_deadline=NOW + timedelta(hours=12),
            source='manual',
            created_at=NOW - timedelta(days=1),
        )
        c05 = self._case(
            case_number='FRL-2024-002',
            status='closing', priority='high',
            customer=frl, case_manager=cm2, customer_contact=cc2,
            intervention_type=it_weld.code,
            site_address='Ponte carroponte 15t — Ferriera Lombarda, Castelli Calepio',
            site_lat='45.6750', site_lng='9.9305',
            title='Overhead crane 15 t — main girder crack detected',
            description=(
                'NDT inspection revealed a 80 mm fatigue crack on the main girder '
                'web near mid-span. Crane taken out of service. Weld repair required.'
            ),
            incident_date=(NOW - timedelta(days=10)).date(),
            estimated_duration=720,
            sla_deadline=NOW - timedelta(days=3),
            source='manual',
            created_at=NOW - timedelta(days=10),
        )
        c06 = self._case(
            case_number='SDA-2024-001',
            status='opening', priority='medium',
            customer=sda, case_manager=cm1,
            intervention_type=it_prev.code,
            site_address='Impianto di depurazione fumi — Siderurgica Adriatica, Taranto',
            site_lat='40.4718', site_lng='17.2417',
            title='Bag filter unit — quarterly preventive maintenance',
            description=(
                'Scheduled Q3 inspection: filter bags visual check, differential '
                'pressure calibration, cleaning pulse timing verification.'
            ),
            incident_date=NOW.date(),
            estimated_duration=300,
            sla_deadline=NOW + timedelta(days=10),
            source='manual',
            created_at=NOW - timedelta(hours=3),
        )
        c07 = self._case(
            case_number='SDA-2024-002',
            status='intervention', priority='high',
            customer=sda, case_manager=cm2,
            intervention_type=it_elec.code,
            site_address='Forno elettrico ad arco n.1 — Siderurgica Adriatica, Taranto',
            site_lat='40.4725', site_lng='17.2430',
            title='Electric arc furnace #1 — electrode arm motor fault',
            description=(
                'Electrode regulation motor E2 failed. Fault code F019 (overcurrent). '
                'Motor winding inspection and probable replacement required.'
            ),
            incident_date=(NOW - timedelta(days=3)).date(),
            estimated_duration=420,
            sla_deadline=NOW + timedelta(days=1),
            source='manual',
            created_at=NOW - timedelta(days=3),
        )
        c08 = self._case(
            case_number='GMS-2024-001',
            status='closed', priority='low',
            customer=gms, case_manager=cm2,
            intervention_type=it_prev.code,
            site_address='Linea zincatura a caldo — Gruppo Metalli Sud, Napoli',
            site_lat='40.8159', site_lng='14.1927',
            title='Hot-dip galvanizing line — annual scheduled shutdown',
            description=(
                'Annual maintenance stop: pot bearings, snout, alloy pump inspection '
                'and replacement of worn zinc pot hardware.'
            ),
            incident_date=(NOW - timedelta(days=30)).date(),
            estimated_duration=1440,
            sla_deadline=NOW - timedelta(days=25),
            source='manual',
            created_at=NOW - timedelta(days=32),
            closed_at=NOW - timedelta(days=26),
            closure_notes='All tasks completed within the planned 3-day window. No unexpected findings.',
        )
        c09 = self._case(
            case_number='GMS-2024-002',
            status='assessment', priority='high',
            customer=gms, case_manager=cm1,
            intervention_type=it_mech.code,
            site_address='Trafilatrice n.4 — Gruppo Metalli Sud, Napoli',
            site_lat='40.8162', site_lng='14.1930',
            title='Wire drawing machine #4 — capstan drive shaft failure',
            description=(
                'Sudden stop due to drive shaft shear at coupling. '
                'Shaft needs emergency machining and replacement.'
            ),
            incident_date=(NOW - timedelta(days=1)).date(),
            estimated_duration=480,
            sla_deadline=NOW + timedelta(days=3),
            source='manual',
            created_at=NOW - timedelta(days=1),
        )
        self.stdout.write(self.style.SUCCESS('  [OK] Cases'))

        # ── Site Interventions ───────────────────────────────────────────────
        # c01 — closed
        i01 = self._intervention(
            case=c01, field_technician=ft3, case_manager=cm1,
            status='completed',
            assigned_at=NOW - timedelta(days=45),
            scheduled_at=NOW - timedelta(days=44),
            site_address=c01.site_address,
            checkin_at=NOW - timedelta(days=44, hours=-8),
            checkin_lat='45.5416', checkin_lng='10.2118',
            checkout_at=NOW - timedelta(days=44, hours=-16),
            technician_notes=(
                'Installed 2.4 m³ of refractory castable around tuyere zone. '
                'Curing time respected. BF3 recommissioned after 6 h.'
            ),
            outcome='resolved',
            estimated_cost=18500.00,
            ai_summary='Emergency refractory patching completed successfully on BF3.',
        )
        # c02 — in progress
        i02 = self._intervention(
            case=c02, field_technician=ft1, case_manager=cm1,
            status='in_progress',
            assigned_at=NOW - timedelta(days=1),
            scheduled_at=NOW - timedelta(hours=6),
            site_address=c02.site_address,
            checkin_at=NOW - timedelta(hours=5),
            checkin_lat='45.5420', checkin_lng='10.2125',
            technician_notes='Gearbox disassembled. Bearing SKF 22232 confirmed failed. Waiting for spare part.',
            estimated_cost=9200.00,
        )
        # c04 — critical, in progress
        i03 = self._intervention(
            case=c04, field_technician=ft2, case_manager=cm2,
            status='in_progress',
            assigned_at=NOW - timedelta(hours=18),
            scheduled_at=NOW - timedelta(hours=16),
            site_address=c04.site_address,
            checkin_at=NOW - timedelta(hours=15),
            checkin_lat='45.6748', checkin_lng='9.9300',
            technician_notes='Old cylinder removed. New cylinder fitted and bled. Pressure test underway.',
            estimated_cost=14800.00,
        )
        # c05 — closing
        i04 = self._intervention(
            case=c05, field_technician=ft3, case_manager=cm2,
            status='completed',
            assigned_at=NOW - timedelta(days=8),
            scheduled_at=NOW - timedelta(days=7),
            site_address=c05.site_address,
            checkin_at=NOW - timedelta(days=7, hours=-7),
            checkin_lat='45.6750', checkin_lng='9.9305',
            checkout_at=NOW - timedelta(days=7, hours=-16),
            technician_notes=(
                'Crack repaired with full-penetration weld (E7018 rod). '
                'Post-weld NDT OK. Crane load-tested at 110% — passed.'
            ),
            outcome='resolved',
            estimated_cost=22000.00,
            ai_summary='Girder crack repaired; crane returned to service after successful load test.',
        )
        # c07 — intervention assigned
        i05 = self._intervention(
            case=c07, field_technician=ft4, case_manager=cm2,
            status='assigned',
            assigned_at=NOW - timedelta(hours=4),
            scheduled_at=NOW + timedelta(hours=2),
            site_address=c07.site_address,
            estimated_cost=6500.00,
        )
        # c08 — closed, completed intervention
        i06 = self._intervention(
            case=c08, field_technician=ft1, case_manager=cm2,
            status='completed',
            assigned_at=NOW - timedelta(days=32),
            scheduled_at=NOW - timedelta(days=30),
            site_address=c08.site_address,
            checkin_at=NOW - timedelta(days=30, hours=-6),
            checkin_lat='40.8159', checkin_lng='14.1927',
            checkout_at=NOW - timedelta(days=28, hours=-18),
            technician_notes='All items on the maintenance checklist completed. Pot hardware replaced.',
            outcome='resolved',
            estimated_cost=31000.00,
        )
        self.stdout.write(self.style.SUCCESS('  [OK] Site interventions'))

        # ── Notifications ────────────────────────────────────────────────────
        admin = User.objects.using('app').filter(role='admin').first()
        if admin:
            self._notify(admin, 'Critical case opened',
                'Case FRL-2024-001: Continuous caster #2 hydraulic failure — SLA < 12 h.')
            self._notify(admin, 'SLA at risk',
                'Case ACN-2024-002: Hot rolling mill gearbox — SLA expires in 2 days.')
        self._notify(cm1, 'New case assigned',
            'Case GMS-2024-002 (Wire drawing #4 shaft failure) assigned to you.')
        self._notify(cm2, 'Intervention completed',
            'Technician Luigi Ricci completed intervention on FRL-2024-002 (crane girder).')
        self._notify(ft1, 'Intervention scheduled',
            'You are assigned to ACN-2024-002 (rolling mill gearbox). Check-in expected at 08:00.')
        self._notify(ft4, 'New assignment',
            'Case SDA-2024-002 assigned. Scheduled at ' +
            (NOW + timedelta(hours=2)).strftime('%d/%m/%Y %H:%M') + '.')
        self.stdout.write(self.style.SUCCESS('  [OK] Notifications'))

        self.stdout.write(self.style.SUCCESS('\nSeed complete. Users password: demo123'))

    # ── private helpers ──────────────────────────────────────────────────────

    def _get_or_create_customer(self, **kwargs):
        code = kwargs.get('code')
        obj, _ = Customer.objects.using('app').get_or_create(
            code=code, defaults=kwargs,
        )
        return obj

    def _get_or_create_itype(self, code, label, description=''):
        obj, _ = InterventionType.objects.using('app').get_or_create(
            code=code, defaults={'label': label, 'description': description},
        )
        return obj
