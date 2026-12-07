-- Apply after add_vendor_marketplace.sql on an existing PostgreSQL database.
CREATE TABLE IF NOT EXISTS public.commission_settings (
    id INTEGER PRIMARY KEY DEFAULT 1,
    customer_rate NUMERIC(5, 2) NOT NULL DEFAULT 0,
    vendor_rate NUMERIC(5, 2) NOT NULL DEFAULT 10,
    updated_by_id INTEGER REFERENCES public.users(id) ON DELETE SET NULL,
    updated_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    CONSTRAINT ck_commission_settings_singleton CHECK (id = 1),
    CONSTRAINT ck_commission_settings_rates
        CHECK (customer_rate >= 0 AND customer_rate <= 100
               AND vendor_rate >= 0 AND vendor_rate <= 100)
);

INSERT INTO public.commission_settings (id, customer_rate, vendor_rate)
VALUES (1, 0, 10)
ON CONFLICT (id) DO NOTHING;

ALTER TABLE public.bookings
    ADD COLUMN IF NOT EXISTS customer_commission_rate NUMERIC(5, 2) NOT NULL DEFAULT 0,
    ADD COLUMN IF NOT EXISTS customer_commission_amount NUMERIC(12, 2) NOT NULL DEFAULT 0;

DO $$
BEGIN
    IF NOT EXISTS (
        SELECT 1 FROM pg_constraint
        WHERE conname = 'ck_booking_customer_commission'
          AND conrelid = 'public.bookings'::regclass
    ) THEN
        ALTER TABLE public.bookings
            ADD CONSTRAINT ck_booking_customer_commission
            CHECK (customer_commission_rate >= 0
                   AND customer_commission_rate <= 100
                   AND customer_commission_amount >= 0);
    END IF;
END
$$;
