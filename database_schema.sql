-- KATI AI 지식 어시스턴트 데이터베이스 스키마

-- 1. 통관 거부 사례 테이블
CREATE TABLE customs_rejection_cases (
    id SERIAL PRIMARY KEY,
    country VARCHAR(100) NOT NULL,
    product_name VARCHAR(200) NOT NULL,
    product_category VARCHAR(100),
    rejection_reason TEXT NOT NULL,
    regulation_violated VARCHAR(500),
    case_date DATE,
    financial_loss_usd DECIMAL(15,2),
    company_size VARCHAR(50),
    resolution_method TEXT,
    prevention_tips TEXT,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

-- 2. 규제 정보 테이블
CREATE TABLE regulations (
    id SERIAL PRIMARY KEY,
    country VARCHAR(100) NOT NULL,
    regulation_name VARCHAR(300) NOT NULL,
    regulation_code VARCHAR(100),
    category VARCHAR(100), -- 라벨링, 안전성, 인증 등
    description TEXT NOT NULL,
    requirements TEXT NOT NULL,
    effective_date DATE,
    last_updated DATE,
    official_source_url TEXT,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

-- 3. 인증/허가 정보 테이블
CREATE TABLE certifications (
    id SERIAL PRIMARY KEY,
    country VARCHAR(100) NOT NULL,
    certification_name VARCHAR(200) NOT NULL,
    certification_type VARCHAR(100), -- HACCP, ISO, FDA 등
    product_categories TEXT[], -- 배열 타입으로 여러 카테고리 저장
    requirements TEXT NOT NULL,
    process_description TEXT,
    required_documents TEXT[],
    processing_time VARCHAR(100),
    cost_range VARCHAR(200),
    validity_period VARCHAR(100),
    renewal_process TEXT,
    contact_info TEXT,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

-- 4. FAQ 테이블
CREATE TABLE faqs (
    id SERIAL PRIMARY KEY,
    category VARCHAR(100) NOT NULL, -- customs, regulation, certification
    question TEXT NOT NULL,
    answer TEXT NOT NULL,
    related_countries VARCHAR(500),
    related_products VARCHAR(500),
    view_count INTEGER DEFAULT 0,
    helpful_count INTEGER DEFAULT 0,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

-- 5. 키워드 매핑 테이블 (검색 최적화용)
CREATE TABLE keyword_mappings (
    id SERIAL PRIMARY KEY,
    keyword VARCHAR(200) NOT NULL,
    category VARCHAR(100) NOT NULL,
    related_table_name VARCHAR(100) NOT NULL,
    related_record_id INTEGER NOT NULL,
    relevance_score DECIMAL(3,2) DEFAULT 1.0,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

-- 6. 사용자 질문 로그 (개선용)
CREATE TABLE user_queries (
    id SERIAL PRIMARY KEY,
    question TEXT NOT NULL,
    tab_category VARCHAR(50) NOT NULL,
    response_generated BOOLEAN DEFAULT FALSE,
    response_helpful BOOLEAN,
    ip_address INET,
    user_agent TEXT,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

-- 인덱스 생성 (검색 성능 향상)
CREATE INDEX idx_customs_country_product ON customs_rejection_cases(country, product_name);
CREATE INDEX idx_regulations_country ON regulations(country);
CREATE INDEX idx_certifications_country ON certifications(country);
CREATE INDEX idx_keywords_keyword ON keyword_mappings(keyword);
CREATE INDEX idx_faqs_category ON faqs(category);

-- 전문 검색을 위한 인덱스
CREATE INDEX idx_customs_rejection_text ON customs_rejection_cases USING gin(to_tsvector('korean', rejection_reason));
CREATE INDEX idx_regulations_text ON regulations USING gin(to_tsvector('korean', description || ' ' || requirements));
CREATE INDEX idx_faqs_text ON faqs USING gin(to_tsvector('korean', question || ' ' || answer));