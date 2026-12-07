from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = 'b3fa7afea3c8'
down_revision: Union[str, Sequence[str], None] = None
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table('КурсВалюты',
    sa.Column('Ключ', sa.Integer(), nullable=False),
    sa.Column('Код', sa.Unicode(length=255), nullable=False),
    sa.Column('Курс', sa.Numeric(precision=12, scale=2), nullable=False),
    sa.Column('Дата', sa.Date(), nullable=False),
    sa.Column('ДатаОбновления', sa.DateTime(), nullable=False),
    sa.PrimaryKeyConstraint('Ключ'),
    sa.UniqueConstraint('Код', 'Дата', name='курс_валюты_uk')
    )
    op.create_table('Отдел',
    sa.Column('Ключ', sa.Integer(), nullable=False),
    sa.Column('Наименование', sa.Unicode(length=255), nullable=False),
    sa.PrimaryKeyConstraint('Ключ'),
    sa.UniqueConstraint('Наименование')
    )
    op.create_table('Сотрудник',
    sa.Column('Ключ', sa.Integer(), nullable=False),
    sa.Column('ФИО', sa.Unicode(length=255), nullable=False),
    sa.Column('ДатаРождения', sa.Date(), nullable=False),
    sa.Column('ДатаПриема', sa.Date(), nullable=False),
    sa.Column('КлючОтдела', sa.Integer(), nullable=False),
    sa.ForeignKeyConstraint(['КлючОтдела'], ['Отдел.Ключ'], name='сотрудник_отдел_fk', onupdate='RESTRICT', ondelete='RESTRICT'),
    sa.PrimaryKeyConstraint('Ключ')
    )


def downgrade() -> None:
    op.drop_table('Сотрудник')
    op.drop_table('Отдел')
    op.drop_table('КурсВалюты')
