"""Real PostgreSQL checks in a unique disposable schema, never existing tables."""
import os
import uuid
import unittest
import pandas as pd
from sqlalchemy import create_engine, event, select, func
from sqlalchemy.schema import CreateSchema, DropSchema
from etl_pipeline_prof import metadata, prices, insert_stock_data, normalize_stock_data
from test_etl import sample

@unittest.skipUnless(os.environ.get('TEST_DATABASE_URL'),'Set TEST_DATABASE_URL to an isolated PostgreSQL test instance')
class PostgreSQLTests(unittest.TestCase):
    def setUp(self):
        self.base=create_engine(os.environ['TEST_DATABASE_URL'])
        if self.base.dialect.name!='postgresql':
            self.base.dispose()
            raise ValueError('PostgreSQL integration tests require PostgreSQL')
        self.schema='portfolio_test_'+uuid.uuid4().hex
        with self.base.begin() as conn: conn.execute(CreateSchema(self.schema))
        self.engine=self.base.execution_options(schema_translate_map={None:self.schema})
        metadata.create_all(self.engine)

    def tearDown(self):
        with self.base.begin() as conn: conn.execute(DropSchema(self.schema,cascade=True))
        self.base.dispose()

    def test_upsert_and_corrected_prices(self):
        data=normalize_stock_data(sample(),'MSFT')
        insert_stock_data(self.engine,data); insert_stock_data(self.engine,data)
        data.loc[0,'close_price']=101
        insert_stock_data(self.engine,data)
        with self.engine.connect() as conn:
            self.assertEqual(conn.scalar(select(func.count()).select_from(prices)),2)
            self.assertEqual(conn.scalar(select(prices.c.close_price).order_by(prices.c.date)),101)

    def test_multiple_symbols(self):
        data=pd.concat([normalize_stock_data(sample(),'MSFT'),normalize_stock_data(sample(),'SPY')])
        self.assertEqual(insert_stock_data(self.engine,data),4)
        with self.engine.connect() as conn:
            self.assertEqual(conn.scalar(select(func.count()).select_from(prices)),4)

    def test_later_batch_failure_rolls_back_whole_load(self):
        data=pd.concat([sample().iloc[[0]]]*102,ignore_index=True)
        data['Date']=pd.bdate_range('2024-01-01',periods=102)
        data=normalize_stock_data(data,'MSFT')
        insert_calls=0
        def fail_second_insert(conn,cursor,statement,parameters,context,executemany):
            nonlocal insert_calls
            if statement.lstrip().upper().startswith('INSERT'):
                insert_calls+=1
                if insert_calls==2: raise RuntimeError('Synthetic batch failure')
        event.listen(self.engine,'before_cursor_execute',fail_second_insert)
        try:
            with self.assertRaises(RuntimeError): insert_stock_data(self.engine,data)
        finally:
            event.remove(self.engine,'before_cursor_execute',fail_second_insert)
        self.assertEqual(insert_calls,2)
        with self.engine.connect() as conn:
            self.assertEqual(conn.scalar(select(func.count()).select_from(prices)),0)

if __name__=='__main__': unittest.main()
