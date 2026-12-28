CREATE TABLE public.sales (
    -- PostgreSQL выдаёт sale_id автоматически, чтобы у каждой строки был свой первичный ключ.
    sale_id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    shop_num INTEGER,
    cash_num INTEGER,
    -- doc_id общий для всех товарных позиций одного чека, поэтому он может повторяться.
    doc_id TEXT NOT NULL,
    item TEXT,
    category TEXT,
    amount INTEGER,
    price NUMERIC(12, 2),
    discount NUMERIC(12, 2),
    -- line_num нумерует позиции внутри чека и обязателен для каждой строки.
    line_num INTEGER NOT NULL,
    -- Номер позиции может повторяться в разных чеках. Уникальна именно пара.
    CONSTRAINT sales_doc_id_line_num_key UNIQUE (doc_id, line_num)
);
