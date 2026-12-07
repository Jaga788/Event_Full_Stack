-- Apply once to the existing PostgreSQL database before deploying the vendor API.
DO $$
DECLARE
    role_constraint RECORD;
BEGIN
    FOR role_constraint IN
        SELECT conname
        FROM pg_constraint
        WHERE conrelid = 'public.users'::regclass
          AND contype = 'c'
          AND lower(pg_get_constraintdef(oid)) LIKE '%role%'
          AND lower(pg_get_constraintdef(oid)) LIKE '%customer%'
    LOOP
        EXECUTE format(
            'ALTER TABLE public.users DROP CONSTRAINT %I',
            role_constraint.conname
        );
    END LOOP;
END
$$;

ALTER TABLE public.users
    ADD CONSTRAINT ck_users_role_values
    CHECK (role IN ('admin', 'organizer', 'customer', 'vendor'));

ALTER TABLE public.service_listings
    ADD COLUMN IF NOT EXISTS vendor_id INTEGER
        REFERENCES public.users(id) ON DELETE RESTRICT,
    ADD COLUMN IF NOT EXISTS vendor_status VARCHAR(20) NOT NULL DEFAULT 'approved',
    ADD COLUMN IF NOT EXISTS vendor_review_note TEXT;

DO $$
BEGIN
    IF NOT EXISTS (
        SELECT 1 FROM pg_constraint
        WHERE conname = 'ck_service_listing_vendor_status'
          AND conrelid = 'public.service_listings'::regclass
    ) THEN
        ALTER TABLE public.service_listings
            ADD CONSTRAINT ck_service_listing_vendor_status
            CHECK (vendor_status IN ('pending', 'approved', 'rejected'));
    END IF;
END
$$;

ALTER TABLE public.bookings
    ADD COLUMN IF NOT EXISTS vendor_id INTEGER
        REFERENCES public.users(id) ON DELETE RESTRICT,
    ADD COLUMN IF NOT EXISTS vendor_status VARCHAR(20) NOT NULL DEFAULT 'not_applicable',
    ADD COLUMN IF NOT EXISTS commission_rate NUMERIC(5, 2) NOT NULL DEFAULT 0,
    ADD COLUMN IF NOT EXISTS commission_amount NUMERIC(12, 2) NOT NULL DEFAULT 0,
    ADD COLUMN IF NOT EXISTS commission_status VARCHAR(20) NOT NULL DEFAULT 'pending';

DO $$
BEGIN
    IF NOT EXISTS (
        SELECT 1 FROM pg_constraint
        WHERE conname = 'ck_booking_vendor_status'
          AND conrelid = 'public.bookings'::regclass
    ) THEN
        ALTER TABLE public.bookings
            ADD CONSTRAINT ck_booking_vendor_status
            CHECK (vendor_status IN ('not_applicable', 'pending', 'accepted',
                                     'declined', 'completed', 'cancelled'));
    END IF;
    IF NOT EXISTS (
        SELECT 1 FROM pg_constraint
        WHERE conname = 'ck_booking_commission'
          AND conrelid = 'public.bookings'::regclass
    ) THEN
        ALTER TABLE public.bookings
            ADD CONSTRAINT ck_booking_commission
            CHECK (commission_rate >= 0 AND commission_rate <= 100
                   AND commission_amount >= 0
                   AND commission_status IN ('pending', 'due', 'settled', 'void'));
    END IF;
END
$$;

CREATE TABLE IF NOT EXISTS public.vendor_profiles (
    id SERIAL PRIMARY KEY,
    user_id INTEGER NOT NULL UNIQUE
        REFERENCES public.users(id) ON DELETE CASCADE,
    business_name VARCHAR(150) NOT NULL,
    description TEXT,
    phone VARCHAR(30) NOT NULL,
    status VARCHAR(20) NOT NULL DEFAULT 'pending',
    rejection_reason TEXT,
    created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    CONSTRAINT ck_vendor_profiles_status
        CHECK (status IN ('pending', 'approved', 'rejected', 'suspended'))
);

CREATE INDEX IF NOT EXISTS ix_service_listings_vendor_id
    ON public.service_listings(vendor_id);
CREATE INDEX IF NOT EXISTS ix_bookings_vendor_id
    ON public.bookings(vendor_id);
CREATE INDEX IF NOT EXISTS ix_vendor_profiles_user_id
    ON public.vendor_profiles(user_id);
