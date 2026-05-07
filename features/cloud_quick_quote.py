"""⑨ 클라우드 간편 견적 생성 — Cloud Quick Quote (기획안 §3-⑨)."""
from __future__ import annotations

from dataclasses import dataclass, field
from typing import Literal

from config.settings import settings


# ─── AWS 서울 리전 참고 가격 (On-Demand, USD/월) ─────────────────────
AWS_EC2_PRICES = {
    "t3.medium":   {"on_demand": 34.00, "reserved_1y": 22.00},
    "m6i.large":   {"on_demand": 69.00, "reserved_1y": 48.00},
    "m6i.xlarge":  {"on_demand": 138.00, "reserved_1y": 96.00},
    "m6i.2xlarge": {"on_demand": 276.00, "reserved_1y": 192.00},
}

AWS_RDS_PRICES = {
    "db.t3.medium": {"on_demand": 60.00, "reserved_1y": 40.00, "multi_az_multiplier": 2.0},
    "db.m6i.large": {"on_demand": 122.00, "reserved_1y": 85.00, "multi_az_multiplier": 2.0},
    "db.m6i.xlarge": {"on_demand": 244.00, "reserved_1y": 171.00, "multi_az_multiplier": 2.0},
}

AWS_EBS_PRICE_PER_GB = 0.08     # gp3, USD/GB/월
AWS_S3_PRICE_PER_TB = 23.00     # Standard, USD/TB/월
AWS_S3_TRANSFER_PRICES = {"under_1tb": 9.0, "1_to_5tb": 85.0, "over_5tb": 170.0}
AWS_NAT_GW_PRICE = 35.00

# ─── GCP 서울 리전 참고 가격 ─────────────────────────────────────────
GCP_GCE_PRICES = {
    "e2-medium":   {"on_demand": 25.00, "committed_1y": 16.00},
    "n2-standard-2": {"on_demand": 60.00, "committed_1y": 42.00},
    "n2-standard-4": {"on_demand": 120.00, "committed_1y": 84.00},
}

GCP_CLOUD_SQL_PRICES = {
    "db-n1-standard-2": {"on_demand": 105.00, "committed_1y": 74.00, "ha_multiplier": 2.0},
    "db-n1-standard-4": {"on_demand": 210.00, "committed_1y": 148.00, "ha_multiplier": 2.0},
}

GCP_GCS_PRICE_PER_TB = 20.00
GCP_PD_PRICE_PER_GB = 0.04
GCP_CLOUD_NAT_PRICE = 28.00

DISCLAIMER = (
    "※ 상기 금액은 공시 가격 기준 참고 견적입니다. "
    "파트너 할인, 실제 사용량, 데이터 전송량에 따라 최종 금액은 변동될 수 있습니다. "
    "정식 견적은 기술팀을 통해 별도 확인 바랍니다."
)


@dataclass
class QuoteLineItem:
    number: int
    service: str
    spec: str
    quantity: str
    on_demand_monthly_usd: float
    reserved_monthly_usd: float


@dataclass
class CloudQuote:
    csp: Literal["AWS", "GCP"]
    region: str
    contract_type: Literal["on_demand", "reserved_1y", "reserved_3y"]
    line_items: list[QuoteLineItem] = field(default_factory=list)
    partner_discount: float = 0.0

    @property
    def subtotal_on_demand(self) -> float:
        return sum(i.on_demand_monthly_usd for i in self.line_items)

    @property
    def subtotal_reserved(self) -> float:
        return sum(i.reserved_monthly_usd for i in self.line_items)

    @property
    def total_on_demand_after_discount(self) -> float:
        return self.subtotal_on_demand * (1 - self.partner_discount)

    @property
    def total_reserved_after_discount(self) -> float:
        return self.subtotal_reserved * (1 - self.partner_discount)

    def format_table(self, show_discount: bool = False) -> str:
        lines = [
            f"### {self.csp} 견적 — {self.region}",
            "",
            f"{'#':<3} {'서비스':<20} {'스펙':<25} {'수량':<15} {'On-Demand':<15} {'예약 1Y':<12}",
            "-" * 95,
        ]
        for item in self.line_items:
            lines.append(
                f"{item.number:<3} {item.service:<20} {item.spec:<25} {item.quantity:<15} "
                f"${item.on_demand_monthly_usd:>8,.0f}    ${item.reserved_monthly_usd:>8,.0f}"
            )
        lines.append("-" * 95)
        lines.append(
            f"{'합계 (월/USD)':<64} "
            f"${self.subtotal_on_demand:>8,.0f}    ${self.subtotal_reserved:>8,.0f}"
        )
        if show_discount and self.partner_discount > 0:
            lines.append(
                f"{'MZC 파트너 할인 적용 후':<64} "
                f"${self.total_on_demand_after_discount:>8,.0f}    "
                f"${self.total_reserved_after_discount:>8,.0f}"
            )
        lines.append("")
        lines.append(DISCLAIMER)
        return "\n".join(lines)


class CloudQuickQuote:
    """대화형 견적 생성기 — 5~7문답으로 견적 완성."""

    def build_aws_quote(
        self,
        ec2_type: str = "m6i.large",
        ec2_count: int = 2,
        rds_type: str = "db.m6i.large",
        rds_multi_az: bool = True,
        rds_engine: str = "MySQL",
        ebs_gb_per_server: int = 100,
        s3_tb: float = 2.0,
        s3_transfer: str = "under_1tb",
        region: str = "서울 (ap-northeast-2)",
        contract_type: str = "reserved_1y",
        include_nat: bool = True,
        apply_partner_discount: bool = False,
    ) -> CloudQuote:
        quote = CloudQuote(
            csp="AWS",
            region=region,
            contract_type=contract_type,
            partner_discount=settings.mzc_partner_discount_aws if apply_partner_discount else 0.0,
        )
        n = 1

        # EC2
        ec2 = AWS_EC2_PRICES.get(ec2_type, AWS_EC2_PRICES["m6i.large"])
        quote.line_items.append(QuoteLineItem(
            number=n, service="EC2 (웹/앱서버)", spec=ec2_type,
            quantity=f"× {ec2_count}대",
            on_demand_monthly_usd=ec2["on_demand"] * ec2_count,
            reserved_monthly_usd=ec2["reserved_1y"] * ec2_count,
        ))
        n += 1

        # RDS
        rds = AWS_RDS_PRICES.get(rds_type, AWS_RDS_PRICES["db.m6i.large"])
        multi_az_mult = rds["multi_az_multiplier"] if rds_multi_az else 1.0
        quote.line_items.append(QuoteLineItem(
            number=n, service=f"RDS {rds_engine}", spec=f"{rds_type} / {'Multi-AZ' if rds_multi_az else 'Single-AZ'}",
            quantity="× 1세트",
            on_demand_monthly_usd=rds["on_demand"] * multi_az_mult,
            reserved_monthly_usd=rds["reserved_1y"] * multi_az_mult,
        ))
        n += 1

        # EBS
        total_ebs_gb = ebs_gb_per_server * ec2_count
        ebs_cost = AWS_EBS_PRICE_PER_GB * total_ebs_gb
        quote.line_items.append(QuoteLineItem(
            number=n, service="EBS gp3", spec="SSD",
            quantity=f"{total_ebs_gb}GB",
            on_demand_monthly_usd=ebs_cost,
            reserved_monthly_usd=ebs_cost,
        ))
        n += 1

        # S3
        s3_cost = AWS_S3_PRICE_PER_TB * s3_tb
        quote.line_items.append(QuoteLineItem(
            number=n, service="S3 스토리지", spec="Standard",
            quantity=f"{s3_tb}TB",
            on_demand_monthly_usd=s3_cost,
            reserved_monthly_usd=s3_cost,
        ))
        n += 1

        # S3 전송
        transfer_cost = AWS_S3_TRANSFER_PRICES.get(s3_transfer, 9.0)
        transfer_label = {"under_1tb": "1TB 미만", "1_to_5tb": "1~5TB", "over_5tb": "5TB+"}
        quote.line_items.append(QuoteLineItem(
            number=n, service="S3 데이터 전송", spec="아웃바운드",
            quantity=transfer_label.get(s3_transfer, ""),
            on_demand_monthly_usd=transfer_cost,
            reserved_monthly_usd=transfer_cost,
        ))
        n += 1

        # NAT Gateway
        if include_nat:
            quote.line_items.append(QuoteLineItem(
                number=n, service="NAT Gateway", spec="서울 리전",
                quantity="1개",
                on_demand_monthly_usd=AWS_NAT_GW_PRICE,
                reserved_monthly_usd=AWS_NAT_GW_PRICE,
            ))

        return quote

    def build_gcp_quote(
        self,
        gce_type: str = "n2-standard-2",
        gce_count: int = 2,
        cloud_sql_type: str = "db-n1-standard-2",
        cloud_sql_ha: bool = True,
        gcs_tb: float = 2.0,
        pd_gb_per_server: int = 100,
        region: str = "서울 (asia-northeast3)",
        contract_type: str = "committed_1y",
        apply_partner_discount: bool = False,
    ) -> CloudQuote:
        quote = CloudQuote(
            csp="GCP",
            region=region,
            contract_type=contract_type,
            partner_discount=settings.mzc_partner_discount_gcp if apply_partner_discount else 0.0,
        )
        n = 1

        # Compute Engine
        gce = GCP_GCE_PRICES.get(gce_type, GCP_GCE_PRICES["n2-standard-2"])
        quote.line_items.append(QuoteLineItem(
            number=n, service="Compute Engine", spec=gce_type,
            quantity=f"× {gce_count}대",
            on_demand_monthly_usd=gce["on_demand"] * gce_count,
            reserved_monthly_usd=gce["committed_1y"] * gce_count,
        ))
        n += 1

        # Cloud SQL
        sql = GCP_CLOUD_SQL_PRICES.get(cloud_sql_type, GCP_CLOUD_SQL_PRICES["db-n1-standard-2"])
        ha_mult = sql["ha_multiplier"] if cloud_sql_ha else 1.0
        quote.line_items.append(QuoteLineItem(
            number=n, service="Cloud SQL", spec=f"{cloud_sql_type} / {'HA' if cloud_sql_ha else 'Single'}",
            quantity="× 1세트",
            on_demand_monthly_usd=sql["on_demand"] * ha_mult,
            reserved_monthly_usd=sql["committed_1y"] * ha_mult,
        ))
        n += 1

        # Persistent Disk
        pd_total = pd_gb_per_server * gce_count
        pd_cost = GCP_PD_PRICE_PER_GB * pd_total
        quote.line_items.append(QuoteLineItem(
            number=n, service="Persistent Disk", spec="SSD",
            quantity=f"{pd_total}GB",
            on_demand_monthly_usd=pd_cost,
            reserved_monthly_usd=pd_cost,
        ))
        n += 1

        # Cloud Storage
        gcs_cost = GCP_GCS_PRICE_PER_TB * gcs_tb
        quote.line_items.append(QuoteLineItem(
            number=n, service="Cloud Storage", spec="Standard",
            quantity=f"{gcs_tb}TB",
            on_demand_monthly_usd=gcs_cost,
            reserved_monthly_usd=gcs_cost,
        ))
        n += 1

        # Cloud NAT
        quote.line_items.append(QuoteLineItem(
            number=n, service="Cloud NAT", spec="서울 리전",
            quantity="1개",
            on_demand_monthly_usd=GCP_CLOUD_NAT_PRICE,
            reserved_monthly_usd=GCP_CLOUD_NAT_PRICE,
        ))

        return quote

    def compare_aws_gcp(self, aws_quote: CloudQuote, gcp_quote: CloudQuote) -> str:
        lines = [
            "# AWS ↔ GCP 비교 견적",
            "",
            aws_quote.format_table(),
            "",
            gcp_quote.format_table(),
            "",
            "## 비교 요약",
            f"| | On-Demand (월/USD) | 예약 1Y (월/USD) |",
            f"|---|---|---|",
            f"| AWS | ${aws_quote.subtotal_on_demand:,.0f} | ${aws_quote.subtotal_reserved:,.0f} |",
            f"| GCP | ${gcp_quote.subtotal_on_demand:,.0f} | ${gcp_quote.subtotal_reserved:,.0f} |",
        ]
        aws_od = aws_quote.subtotal_on_demand
        gcp_od = gcp_quote.subtotal_on_demand
        if aws_od < gcp_od:
            diff_pct = (gcp_od - aws_od) / gcp_od * 100
            lines.append(f"\n→ AWS가 On-Demand 기준 약 {diff_pct:.1f}% 저렴")
        else:
            diff_pct = (aws_od - gcp_od) / aws_od * 100
            lines.append(f"\n→ GCP가 On-Demand 기준 약 {diff_pct:.1f}% 저렴")
        return "\n".join(lines)

    def interactive_quote_session(self) -> str:
        """CLI 대화형 견적 세션 — main.py에서 호출."""
        print("\n🤖 Aero: AWS 월 예상 견적서를 만들어 드릴게요. 몇 가지만 여쭤볼게요. (약 5분 소요)")

        # Q1 — CSP
        print("\n① CSP를 선택해 주세요.\n  A) AWS  B) GCP  C) AWS + GCP 비교")
        csp_choice = input("선택: ").strip().upper()

        # Q2 — 컴퓨팅
        print("\n② 웹/앱 서버 (EC2/GCE) 인스턴스 사이즈\n  A) 소형  B) 중형  C) 대형")
        size_map = {
            "A": ("t3.medium", "e2-medium"),
            "B": ("m6i.large", "n2-standard-2"),
            "C": ("m6i.xlarge", "n2-standard-4"),
        }
        size_choice = input("선택: ").strip().upper()
        aws_ec2, gcp_gce = size_map.get(size_choice, size_map["B"])
        ec2_count = int(input("몇 대가 필요한가요? (기본 2): ").strip() or "2")

        # Q3 — DB
        print("\n③ 데이터베이스\n  A) MySQL  B) PostgreSQL  C) Aurora")
        db_engine = {"A": "MySQL", "B": "PostgreSQL", "C": "Aurora"}.get(
            input("엔진 선택: ").strip().upper(), "MySQL"
        )
        multi_az_input = input("Multi-AZ 필요? (Y/N, 기본 Y): ").strip().upper()
        multi_az = multi_az_input != "N"

        # Q4 — 스토리지
        ebs_gb = int(input("\n④ EBS 서버 1대당 GB (기본 100): ").strip() or "100")
        s3_tb = float(input("S3 용량 TB (기본 2): ").strip() or "2")
        print("S3 아웃바운드 전송: A) 1TB 미만  B) 1~5TB  C) 5TB+")
        transfer_map = {"A": "under_1tb", "B": "1_to_5tb", "C": "over_5tb"}
        s3_transfer = transfer_map.get(input("선택: ").strip().upper(), "under_1tb")

        # Q5 — 할인
        discount_input = input("\n⑤ MZC 파트너 할인 적용? (Y/N, 기본 N): ").strip().upper()
        apply_discount = discount_input == "Y"

        output = []

        if csp_choice in ("A", "C"):
            aws_q = self.build_aws_quote(
                ec2_type=aws_ec2, ec2_count=ec2_count,
                rds_type="db.m6i.large", rds_multi_az=multi_az, rds_engine=db_engine,
                ebs_gb_per_server=ebs_gb, s3_tb=s3_tb, s3_transfer=s3_transfer,
                apply_partner_discount=apply_discount,
            )
            output.append(aws_q.format_table(show_discount=apply_discount))

        if csp_choice in ("B", "C"):
            gcp_q = self.build_gcp_quote(
                gce_type=gcp_gce, gce_count=ec2_count,
                cloud_sql_ha=multi_az, gcs_tb=s3_tb,
                pd_gb_per_server=ebs_gb,
                apply_partner_discount=apply_discount,
            )
            output.append(gcp_q.format_table(show_discount=apply_discount))

        if csp_choice == "C":
            output = [self.compare_aws_gcp(aws_q, gcp_q)]

        return "\n\n".join(output)
