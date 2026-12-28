CREATE TABLE public.sales (
    sale_id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    shop_num INTEGER,
    cash_num INTEGER,
    doc_id TEXT NOT NULL,
    item TEXT,
    category TEXT,
    amount INTEGER,
    price NUMERIC(12, 2),
    discount NUMERIC(12, 2),
    line_num INTEGER NOT NULL,
    -- Ключ идемпотентной загрузки. Порядок позиций внутри чека задаёт CSV.
    CONSTRAINT sales_doc_id_line_num_key UNIQUE (doc_id, line_num)
);
